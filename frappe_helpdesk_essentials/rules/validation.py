"""Save-time checks shared by triggers and automations."""

from typing import Any

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import get_datetime, getdate, strip_html_tags, validate_email_address

CONDITION_CATEGORIES = {
    "trigger": ("Ticket", "Requester", "Current User"),
    "automation": ("Ticket", "Requester"),
}
ACTION_CATEGORIES = ("Ticket", "Requester", "Notify By")
SPECIAL_TICKET_ACTIONS = ("_add_tags", "_remove_tags", "_set_tags", "_assignee", "_add_comment", "_autoreply")
TAG_ACTIONS = ("_add_tags", "_remove_tags", "_set_tags")


OPERATORS = {
    "==",
    "!=",
    "<",
    ">",
    "<=",
    ">=",
    "is",
    "in",
    "not in",
    "like",
    "not like",
    "between",
    "changed",
    "not_changed",
    "changed_from",
    "not_changed_from",
    "changed_to",
    "not_changed_to",
}
CONJUNCTIONS = ("and", "or")
# Condition keys that are not HD Ticket fields, per kind of rule.
SPECIAL_CONDITION_FIELDS = {
    "trigger": {
        "_ticket_event",
        "_assignee",
        "_tags",
        "_comment",
        "_comment_text",
        "_communication",
        "_communication_text",
        "_ticket_received_on",
        "_communication_received_on",
    },
    "automation": {
        "_assignee",
        "_tags",
        "_comment",
        "_communication",
        "_hours_since_created",
        "_hours_since_update",
        "_hours_since_requester_update",
        "_hours_since_assignee_update",
    },
}
STANDARD_TICKET_FIELDS = ("name", "creation", "modified")


def validate_conditions(doc: Document, context: str) -> None:
    """Condition JSON is a tree the engine can evaluate: groups hold conditions and "and" / "or", never nothing,
    and every condition names a category, field and operator this kind of rule supports.

    The engine skips what fails here, but a rule saved like that would never do what it says.
    """
    for fieldname in ("meet_all", "meet_any"):
        raw = doc.get(fieldname)
        if not raw:
            continue
        label = doc.meta.get_label(fieldname)
        try:
            conditions = frappe.parse_json(raw)
        except ValueError:
            frappe.throw(_("{0} is not valid JSON.").format(label))
        if not conditions:
            continue
        if not isinstance(conditions, list):
            frappe.throw(_("{0} must be a list of conditions.").format(label))
        _check_group(conditions, context, label)


def _check_group(group: list, context: str, label: str) -> None:
    from frappe_helpdesk_essentials.rules.engine import is_leaf

    if not any(not isinstance(item, str) for item in group):
        frappe.throw(_("{0} has a group without conditions.").format(label))
    for item in group:
        if isinstance(item, str):
            if item.strip().lower() not in CONJUNCTIONS:
                frappe.throw(
                    _("{0}: {1} is not a condition, or a conjunction (and / or).").format(label, frappe.bold(item))
                )
        elif is_leaf(item):
            _check_condition(item, context, label)
        elif isinstance(item, list):
            _check_group(item, context, label)
        else:
            frappe.throw(_("{0}: {1} is not a condition.").format(label, frappe.bold(frappe.as_json(item))))


def _check_condition(condition: list, context: str, label: str) -> None:
    category, field, operator, _value = condition
    # A Current User condition has no field, as in the engine.
    if not (category and operator and (field or category == "Current User")):
        frappe.throw(_("{0} has an incomplete condition. Pick its field and operator, or remove it.").format(label))
    allowed = CONDITION_CATEGORIES[context]
    if category not in allowed:
        frappe.throw(
            _("Condition category {0} is not supported here. Use one of: {1}.").format(
                frappe.bold(category), ", ".join(allowed)
            )
        )
    if operator not in OPERATORS:
        frappe.throw(_("Operator {0} is not supported.").format(frappe.bold(operator)))
    if category == "Ticket" and not is_ticket_condition_field(field, context):
        frappe.throw(_("Field {0} does not exist on HD Ticket.").format(frappe.bold(field)))
    if category == "Requester" and not requester_field(field):
        frappe.throw(_("Field {0} does not exist on HD Customer or Contact.").format(frappe.bold(field)))


def validate_rule_can_run(doc: Document, kind: str) -> None:
    """An enabled rule needs a condition and an action, or it would never run. `kind` is translated.

    The create dialog saves a rule without them disabled.
    """
    if doc.disabled:
        return
    has_conditions = any(_has_conditions(doc.get(fieldname)) for fieldname in ("meet_all", "meet_any"))
    if not has_conditions or not doc.actions:
        frappe.throw(_("Add at least one condition and one action, or disable the {0}.").format(kind))


def _has_conditions(raw) -> bool:
    """`raw` has passed validate_conditions, so it parses."""
    conditions = frappe.parse_json(raw) if raw else []
    return bool(conditions) and isinstance(conditions, list)


def is_ticket_condition_field(field: str, context: str) -> bool:
    if field in SPECIAL_CONDITION_FIELDS[context] or field in STANDARD_TICKET_FIELDS:
        return True
    if context == "automation" and field.lower().startswith("_hours_since_status_"):
        return True
    return frappe.get_meta("HD Ticket").has_field(field)


def requester_field(field: str) -> tuple[str, str] | None:
    """`(doctype, fieldname)` of a Requester condition or action field, or None when there is no such field."""
    from frappe_helpdesk_essentials.rules.engine import split_requester_field

    doctype, fieldname = split_requester_field(field)
    return (doctype, fieldname) if fieldname and frappe.get_meta(doctype).has_field(fieldname) else None


def validate_actions(doc: Document) -> None:
    """Each action row has a supported category and target, and what its category needs to run."""
    from frappe_helpdesk_essentials.rules.engine import TICKET_MUTATION_DENYLIST

    ticket_meta = frappe.get_meta("HD Ticket")
    for action in doc.actions:
        if action.category and action.category not in ACTION_CATEGORIES:
            frappe.throw(
                _("Action category {0} is not supported. Use one of: {1}.").format(
                    frappe.bold(action.category), ", ".join(ACTION_CATEGORIES)
                )
            )
        if action.category == "Ticket" and action.sub_category:
            if action.sub_category == "_user_tags":
                # The ticket's Tags field: setting it replaces the tags, which is what Set Tags does.
                action.sub_category = "_set_tags"
            if action.sub_category in TICKET_MUTATION_DENYLIST:
                frappe.throw(_("{0} cannot be set by a rule.").format(frappe.bold(action.sub_category)))
            if action.sub_category not in SPECIAL_TICKET_ACTIONS and not ticket_meta.has_field(action.sub_category):
                frappe.throw(_("Field {0} does not exist on HD Ticket.").format(frappe.bold(action.sub_category)))
            if action.sub_category in TAG_ACTIONS:
                # An empty Set Tags is allowed: it removes every tag.
                _check_tags(action.value)
            elif action.sub_category not in SPECIAL_TICKET_ACTIONS:
                check_value(ticket_meta.get_field(action.sub_category), action.value)
        if action.category == "Requester" and action.sub_category:
            target = requester_field(action.sub_category)
            if not target:
                frappe.throw(
                    _("Field {0} does not exist on HD Customer or Contact.").format(frappe.bold(action.sub_category))
                )
            check_value(frappe.get_meta(target[0]).get_field(target[1]), action.value)
        if action.category == "Requester" and not action.sub_category and action.value:
            validate_email_address(action.value, throw=True)
        if action.sub_category in ("_autoreply", "_add_comment"):
            if not strip_html_tags(action.message or "").strip():
                frappe.throw(_("A message is required for an autoreply or comment action."))
        if action.category == "Notify By" and action.sub_category and action.value:
            if not strip_html_tags(action.message or "").strip():
                frappe.throw(_("A message is required for a Notify By action."))
            if not (action.subject or "").strip():
                frappe.throw(_("A subject is required for a Notify By action."))


TAG_LENGTH = 140  # Tag is named by its text, and document names are at most 140 characters.


def _check_tags(value: str | None) -> None:
    for tag in (value or "").split(","):
        if len(tag.strip()) > TAG_LENGTH:
            frappe.throw(_("Tag {0} is longer than {1} characters.").format(frappe.bold(tag.strip()), TAG_LENGTH))


def check_value(df: Any, value: Any) -> None:
    """A value a rule or macro writes to a field must be one the field can hold, or the save would fail."""
    if df is None or value in (None, ""):
        return
    label = frappe.bold(_(df.label or df.fieldname))
    text = str(value).strip()
    if df.fieldtype == "Link" and df.options and not frappe.db.exists(df.options, text):
        frappe.throw(_("{0}: {1} {2} does not exist.").format(label, _(df.options), frappe.bold(text)))
    elif df.fieldtype == "Select":
        options = [option for option in (df.options or "").split("\n") if option]
        if options and text not in options:
            frappe.throw(_("{0} must be one of: {1}.").format(label, ", ".join(options)))
    elif df.fieldtype == "Check" and text not in ("0", "1"):
        frappe.throw(_("{0} must be 0 or 1.").format(label))
    elif df.fieldtype in ("Int", "Float", "Currency", "Percent", "Duration", "Rating"):
        try:
            float(text)
        except ValueError:
            frappe.throw(_("{0} must be a number.").format(label))
    elif df.fieldtype in ("Date", "Datetime"):
        try:
            getdate(text) if df.fieldtype == "Date" else get_datetime(text)
        except ValueError, OverflowError, frappe.ValidationError:
            frappe.throw(_("{0} must be a date.").format(label))
