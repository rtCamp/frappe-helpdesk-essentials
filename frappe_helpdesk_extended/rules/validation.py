"""Save-time checks shared by triggers and automations."""

from typing import Any

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import strip_html_tags

CONDITION_CATEGORIES = {
    "trigger": ("Ticket", "Requester", "Current User"),
    "automation": ("Ticket", "Requester"),
}
ACTION_CATEGORIES = ("Ticket", "Requester", "Notify By")
SPECIAL_TICKET_ACTIONS = ("_add_tags", "_remove_tags", "_assignee", "_add_comment", "_autoreply")


def validate_conditions(doc: Document, context: str) -> None:
    """Condition JSON parses, and every leaf names a category this kind of rule evaluates."""
    from frappe_helpdesk_extended.rules.engine import is_leaf

    allowed = CONDITION_CATEGORIES[context]
    for fieldname in ("meet_all", "meet_any"):
        raw = doc.get(fieldname)
        if not raw:
            continue
        try:
            conditions = frappe.parse_json(raw)
        except ValueError:
            frappe.throw(_("{0} is not valid JSON.").format(doc.meta.get_label(fieldname)))
        if not conditions:
            continue
        if not isinstance(conditions, list):
            frappe.throw(_("{0} must be a list of conditions.").format(doc.meta.get_label(fieldname)))
        for leaf in _leaves(conditions, is_leaf):
            category = leaf[0]
            if category and category not in allowed:
                frappe.throw(
                    _("Condition category {0} is not supported here. Use one of: {1}.").format(
                        frappe.bold(category), ", ".join(allowed)
                    )
                )


def _leaves(conditions: list, is_leaf: Any) -> list[list]:
    found = []
    for item in conditions:
        if is_leaf(item):
            found.append(item)
        elif isinstance(item, list):
            found.extend(_leaves(item, is_leaf))
    return found


def validate_actions(doc: Document) -> None:
    """Each action row has a supported category and target, and what its category needs to run."""
    from frappe_helpdesk_extended.rules.engine import TICKET_MUTATION_DENYLIST

    ticket_meta = frappe.get_meta("HD Ticket")
    for action in doc.actions:
        if action.category and action.category not in ACTION_CATEGORIES:
            frappe.throw(
                _("Action category {0} is not supported. Use one of: {1}.").format(
                    frappe.bold(action.category), ", ".join(ACTION_CATEGORIES)
                )
            )
        if action.category == "Ticket" and action.sub_category:
            if action.sub_category in TICKET_MUTATION_DENYLIST:
                frappe.throw(
                    _("{0} is set automatically and cannot be changed by a rule.").format(
                        frappe.bold(action.sub_category)
                    )
                )
            if action.sub_category not in SPECIAL_TICKET_ACTIONS and not ticket_meta.has_field(action.sub_category):
                frappe.throw(_("Field {0} does not exist on HD Ticket.").format(frappe.bold(action.sub_category)))
        if action.sub_category in ("_autoreply", "_add_comment"):
            if not strip_html_tags(action.message or "").strip():
                frappe.throw(_("Message is required for {0} action").format(action.sub_category))
        if action.category == "Notify By" and action.sub_category and action.value:
            if not strip_html_tags(action.message or "").strip():
                frappe.throw(_("Message is required for Notify By action"))
            if not (action.subject or "").strip():
                frappe.throw(_("Subject is required for Notify By action"))
