"""Condition evaluation and actions shared by triggers and automations.

Condition and action JSON follow the contract in the README. Actions update the in-memory ticket at once,
so later triggers in the same run see each change; ticket field writes are collected in `pending` and
flushed once by the caller (`flush_pending`).
"""

import json
import re
from collections.abc import Callable, Iterable, Iterator
from contextlib import contextmanager
from typing import Any

import frappe

# The public `add` always checks permissions; `_add` takes `ignore_permissions`, which rules need as
# they assign on behalf of the system.
from frappe.desk.form.assign_to import _add as assign_add
from frappe.desk.form.assign_to import clear as assign_clear
from frappe.email.email_body import get_message_id
from frappe.model.document import Document
from frappe.utils import (
    cint,
    flt,
    get_datetime,
    get_string_between,
    now,
    now_datetime,
    split_emails,
    strip_html_tags,
)
from helpdesk.consts import SERVER_COMPUTED_FIELDS
from helpdesk.helpdesk.doctype.hd_settings.helpers import get_default_email_content
from helpdesk.utils import is_agent

from frappe_helpdesk_essentials.common import names
from frappe_helpdesk_essentials.common.local import local
from frappe_helpdesk_essentials.rules.jinja import (
    restricted_render_template,
    safe_ticket_dict,
    safe_user_dict,
)
from frappe_helpdesk_essentials.rules.status import status_change_values
from frappe_helpdesk_essentials.rules.tags import apply_tag_changes, ensure_tag_master, split_tags, tags_csv

# Key in a ticket's pending writes that carries the new assignee (None = unassign); flush_pending applies it
# through assign_to rather than as a field.
ASSIGNEE_KEY = "__assignee__"
# Tag actions are collected as changes: {lowercased tag: tag} added, and lowercased tags removed.
TAGS_ADDED_KEY = "__tags_added__"
TAGS_REMOVED_KEY = "__tags_removed__"
# After a Set Tags action, the ticket's whole tag set instead: {lowercased tag: tag}.
TAGS_SET_KEY = "__tags_set__"

TICKET_MUTATION_DENYLIST = {
    # Maintained by the app on status changes; a direct write would bypass that logic.
    names.STATUS_CHANGED_ON,
    names.SOLVED_ON,
    names.DIRECT_CLOSED_ON,
    # Owned by the held "created" pass (common.rules_bridge).
    names.CREATED_PASS_PENDING,
    # Assignment goes through the `_assignee` action and assign_to.
    "_assign",
    # Helpdesk validates the customer against the contact on save; a rule cannot keep the two consistent.
    "customer",
    # Helpdesk's SLA and response bookkeeping, derived on save from the status and the conversation.
    *SERVER_COMPUTED_FIELDS,
    "agreement_status",
    "total_hold_time",
    # Written only by the AI triage job; the other AI fields (intent, sentiment) stay settable.
    *names.TRIAGE_READ_ONLY_FIELDS,
}

CONTACT_PREFIX = "contact."

# Shared by triggers and automations.
logger = frappe.logger("hdx-rules", max_size=5_000_000)


def is_leaf(item: Any) -> bool:
    """Whether an item is a leaf condition, `[category, field, operator, value]`."""
    return isinstance(item, list) and len(item) == 4 and isinstance(item[0], str) and isinstance(item[1], str)


def evaluate_conditions(
    ticket: Document,
    tree: list,
    event: str = "updated",
    before_doc: Document | frappe._dict | None = None,
    default_conjunction: str = "and",
    comment: Document | None = None,
    communication: Document | None = None,
    *,
    leaf_evaluator: Callable[..., bool],
) -> bool:
    """Evaluate a condition tree against a ticket.

    Nested lists are groups, strings set the conjunction for the rest of their group, and leaves go to
    `leaf_evaluator(ticket, condition, **context)`. The tree is walked iteratively, deepest groups first.
    """
    if not tree:
        return True

    stack = [tree]
    post_order = []
    while stack:
        node = stack.pop()
        post_order.append(node)
        for element in node:
            if isinstance(element, list) and not is_leaf(element):
                stack.append(element)

    group_results: dict[int, bool] = {}
    for node in reversed(post_order):
        conjunction = default_conjunction
        results = []
        for element in node:
            if isinstance(element, str):
                conjunction = element.strip().lower()
            elif is_leaf(element):
                results.append(
                    leaf_evaluator(
                        ticket,
                        element,
                        event=event,
                        before_doc=before_doc,
                        comment=comment,
                        communication=communication,
                    )
                )
            elif isinstance(element, list):
                results.append(group_results.get(id(element), False))
        # A group without conditions matches nothing; save-time validation refuses one.
        group_results[id(node)] = (any(results) if conjunction == "or" else all(results)) if results else False

    return group_results.get(id(tree), False)


def compare(
    actual: str,
    operator: str,
    expected: Any,
    before_actual: str | None = None,
    doctype: str | None = None,
    fieldname: str | None = None,
) -> bool:
    """Apply a condition operator to a field value.

    `==`, `!=`, like and the changed operators ignore case; the changed operators are False without
    `before_actual`.
    """
    meta = frappe.get_meta(doctype) if doctype else None
    field_meta = meta.get_field(fieldname) if meta and fieldname else None
    field_type = field_meta.fieldtype if field_meta else None
    if operator == "changed":
        if before_actual is None:
            return False
        return actual.lower() != before_actual.lower()
    elif operator == "not_changed":
        if before_actual is None:
            return False
        return actual.lower() == before_actual.lower()
    elif operator == "changed_from":
        if before_actual is None:
            return False
        return before_actual.lower() == str(expected).lower() and actual.lower() != before_actual.lower()
    elif operator == "not_changed_from":
        if before_actual is None:
            return False
        return not (before_actual.lower() == str(expected).lower() and actual.lower() != before_actual.lower())
    elif operator == "changed_to":
        if before_actual is None:
            return False
        return actual.lower() == str(expected).lower() and before_actual.lower() != actual.lower()
    elif operator == "not_changed_to":
        if before_actual is None:
            return False
        return not (actual.lower() == str(expected).lower() and before_actual.lower() != actual.lower())
    elif operator == "is":
        if expected == "set":
            return bool(actual.strip())
        if expected == "not set":
            return not bool(actual.strip())
        return False
    elif operator in ("in", "not in"):
        if isinstance(expected, list):
            values = [str(v).strip() for v in expected]
        else:
            values = [v.strip() for v in str(expected).split(",")]
        result = actual in values
        return result if operator == "in" else not result
    elif operator in ("like", "not like"):
        pattern = re.escape(str(expected))
        result = bool(re.search(pattern, actual, re.IGNORECASE))
        return result if operator == "like" else not result
    elif operator == "between":
        if isinstance(expected, list | tuple) and len(expected) == 2:
            from_value, to_value = str(expected[0]), str(expected[1])
        else:
            parts = str(expected).split(",")
            from_value = parts[0].strip() if parts else ""
            to_value = parts[1].strip() if len(parts) > 1 else ""
        bounds = _comparable(actual, from_value, field_type), _comparable(actual, to_value, field_type)
        if None in bounds:
            return False
        (actual_low, low), (actual_high, high) = bounds
        return low <= actual_low and actual_high <= high
    elif operator == "==":
        return _equals(actual, expected, field_type)
    elif operator == "!=":
        return not _equals(actual, expected, field_type)
    elif operator in ("<", ">", "<=", ">="):
        pair = _comparable(actual, expected, field_type)
        if pair is None:
            return False
        actual_value, expected_value = pair
        if operator == "<":
            return actual_value < expected_value
        elif operator == ">":
            return actual_value > expected_value
        elif operator == "<=":
            return actual_value <= expected_value
        elif operator == ">=":
            return actual_value >= expected_value

    return False


NUMERIC_FIELDTYPES = ("Int", "Float", "Currency", "Percent", "Duration", "Rating")


def _equals(actual: str, expected: Any, field_type: str | None) -> bool:
    """Case-insensitive equality; a Check field takes Yes / No (as the editor stores it) or 1 / 0, and number
    fields compare as numbers, so "0.50" equals 0.5."""
    if field_type == "Check":
        wanted = str(expected).strip().lower()
        if wanted not in ("yes", "no", "1", "0"):
            return False
        return cint(actual) == (1 if wanted in ("yes", "1") else 0)
    if field_type in NUMERIC_FIELDTYPES and str(actual).strip() and str(expected).strip():
        try:
            return flt(actual) == flt(expected)
        except ValueError, TypeError:
            return False
    return actual.lower() == str(expected).lower()


_ISO_DATE = re.compile(r"^\d{4}-\d{2}-\d{2}")


def _comparable(actual: Any, expected: Any, field_type: str | None) -> tuple[Any, Any] | None:
    """Both values as numbers, or as datetimes for date fields and ISO dates; None when they cannot be ordered."""
    actual, expected = str(actual).strip(), str(expected).strip()
    if not actual or not expected:
        return None
    if field_type not in ("Date", "Datetime"):
        try:
            return float(actual), float(expected)
        except ValueError:
            pass
    if field_type in ("Date", "Datetime") or (_ISO_DATE.match(actual) and _ISO_DATE.match(expected)):
        try:
            return get_datetime(actual), get_datetime(expected)
        except ValueError, TypeError, OverflowError:
            return None
    return None


def _empty_customer() -> dict[str, str]:
    """An HD Customer with every field empty, for a ticket without one; built once per request."""
    return local(
        "hdx_rules_empty_customer",
        lambda: {field.fieldname: "" for field in frappe.get_meta("HD Customer").fields if field.fieldname},
    )


def apply_ctx(raw: str, ticket: Document | dict, is_automation: bool = False) -> str:
    """Render a rule's template against the ticket in the restricted Jinja environment.

    Automations run without a session user, so their context has no `current_user`. A template that fails to
    render is logged and yields "", so callers skip the message instead of sending raw template syntax.
    """
    if not raw or ("{" not in raw and "%" not in raw):
        return raw

    customer_ctx = _empty_customer()
    if ticket.get("customer"):
        customer_ctx = frappe.get_cached_doc("HD Customer", ticket.customer).as_dict()

    full_ticket_data = ticket if isinstance(ticket, dict) else ticket.as_dict()
    requester_email = full_ticket_data.get("raised_by")
    requester_user = frappe.db.get_value("User", {"email": requester_email}, "name") if requester_email else None

    template_ctx = {
        "ticket": safe_ticket_dict(full_ticket_data),
        "customer": customer_ctx,
        "requester": safe_user_dict(requester_user),
    }

    if not is_automation:
        template_ctx["current_user"] = safe_user_dict(frappe.session.user)

    try:
        return restricted_render_template(raw, template_ctx)
    except Exception:
        frappe.log_error(
            title="Rules: template failed to render",
            message=f"Ticket {ticket.get('name')}\n\n{frappe.get_traceback()}",
            reference_doctype="HD Ticket",
            reference_name=ticket.get("name"),
        )
        return ""


def eval_tags_condition(ticket: Document, operator: str, expected: str | list[str]) -> bool:
    """Whether the ticket has any (`in`) or none (`not in`) of the expected tags.

    `expected` is a list or a comma-separated string; an empty one always matches.
    """
    ticket_tags = set(split_tags(ticket.get("_user_tags")))

    if isinstance(expected, list):
        expected_tags = {tag.strip() for tag in expected if str(tag).strip()}
    else:
        expected_tags = set(split_tags(str(expected)))

    if not expected_tags:
        return True

    if operator == "in":
        return bool(expected_tags & ticket_tags)
    if operator == "not in":
        return not bool(expected_tags & ticket_tags)
    return False


def resolve_assignee_sentinel(ticket: Document, value: str) -> str | None:
    """Resolve the `(current_user)` and `(requester)` sentinels of an assignee action to an email."""
    token = value.strip().lower()

    if token == "(current_user)":
        user = frappe.session.user
        if user and user != "Guest":
            return user_email(user)
        return None

    if token == "(requester)":
        return ticket.raised_by or None

    return value


def compute_assignee(ticket: Document, value: str) -> str | None:
    """The user an `_assignee` action assigns (None = unassign), reflected in the in-memory `_assign`."""
    ticket.set("_assign", None)
    user = value.strip() if value else ""
    if user and user != "-":
        resolved = resolve_assignee_sentinel(ticket, user)
        if resolved:
            ticket.set("_assign", json.dumps([resolved]))
            return resolved
    return None


def apply_assignee(ticket: Document, value: str | None) -> None:
    """Replace the ticket's assignees with `value`, or unassign everyone, through Frappe's assign_to.

    A user who cannot be assigned (no such user, or a disabled one) leaves the assignees as they are, and a
    ticket already assigned to just `value` is left alone, so a rule that runs again does not reassign it.
    """
    if value and not frappe.db.get_value("User", value, "enabled"):
        frappe.log_error(
            title="Trigger / Automation: assignee is not an enabled user",
            message=f"Ticket {ticket.name} was not reassigned: '{value}' is not an enabled user.",
            reference_doctype="HD Ticket",
            reference_name=ticket.name,
        )
        return
    current = json.loads(frappe.db.get_value("HD Ticket", ticket.name, "_assign") or "[]")
    if current == ([value] if value else []):
        return
    try:
        # Rule actions are configured by managers and run no matter who saved the ticket.
        assign_clear("HD Ticket", ticket.name, ignore_permissions=True)
        if value:
            assign_add({"doctype": "HD Ticket", "name": ticket.name, "assign_to": [value]}, ignore_permissions=True)
    except Exception:
        frappe.log_error(
            title="Trigger / Automation: failed to assign",
            message=f"Ticket {ticket.name}, user '{value}'\n\n{frappe.get_traceback()}",
            reference_doctype="HD Ticket",
            reference_name=ticket.name,
        )


def apply_actions(
    ticket: Document,
    rule: Document | frappe._dict,
    ordered_actions: Iterable[Document | frappe._dict],
    is_automation: bool = False,
    *,
    pending: dict,
) -> None:
    """Apply the rule's action rows to the ticket.

    The in-memory ticket is updated at once so later triggers in the same run see each change. Field writes
    collect in `pending`, keyed by `(doctype, name)`, for the caller to flush.
    """
    ticket_key = ("HD Ticket", ticket.name)

    for action in ordered_actions:
        category = action.category
        sub_category = action.sub_category
        value = action.value

        if category == "Ticket" and sub_category in ("_add_tags", "_remove_tags", "_set_tags"):
            tag_list = split_tags(value)
            removing = sub_category == "_remove_tags"
            for tag in () if removing else tag_list:
                ensure_tag_master(tag)
            if sub_category == "_set_tags":
                _note_tag_set(ticket, pending.setdefault(ticket_key, {}), tag_list)
            else:
                _note_tag_change(ticket, pending.setdefault(ticket_key, {}), tag_list, not removing)

        elif category == "Ticket" and sub_category == "_assignee":
            if is_automation and (value or "").strip().lower() == "(current_user)":
                # An automation has no current user; assigning would fall back to the scheduler's user.
                logger.warning(f"Automation {rule.name}: (current_user) assignee skipped on ticket {ticket.name}")
                continue
            pending.setdefault(ticket_key, {})[ASSIGNEE_KEY] = compute_assignee(ticket, value)

        elif category == "Ticket" and sub_category == "_add_comment":
            _apply_add_comment(ticket, action, is_automation)

        elif category == "Ticket" and sub_category == "_autoreply":
            # Sent to the requester from the system sender.
            raw = action.message or ""
            if not raw:
                continue

            content = apply_ctx(raw, ticket, is_automation=is_automation)
            if not strip_html_tags(content).strip():
                continue

            subject = f"Re: {ticket.subject}"
            recipients = [ticket.raised_by]
            if recipients[0] == "Administrator":
                admin_email = frappe.get_value("User", "Administrator", "email")
                recipients = [admin_email]

            create_communication(
                subject,
                content,
                ticket,
                recipients,
                to_requester=True,
                error_string="Automation" if is_automation else "Trigger",
            )

        elif category == "Ticket" and sub_category:
            if not ticket.meta.has_field(sub_category):
                frappe.log_error(
                    title="Rules: skipped invalid field",
                    message=(
                        f"Rule '{rule.name}' action tried to set field '{sub_category}' on ticket {ticket.name}, "
                        f"which does not exist on HD Ticket. "
                        f"Remove this action or choose a valid field."
                    ),
                    reference_doctype="HD Ticket",
                    reference_name=ticket.name,
                )
                continue
            if sub_category in TICKET_MUTATION_DENYLIST:
                frappe.log_error(
                    title="Rules: blocked write to protected field",
                    message=(
                        f"Rule '{rule.name}' action tried to set protected field '{sub_category}' on ticket "
                        f"{ticket.name}, which is managed automatically. Remove this action."
                    ),
                    reference_doctype="HD Ticket",
                    reference_name=ticket.name,
                )
                continue
            ticket_updates = pending.setdefault(ticket_key, {})
            ticket_updates[sub_category] = value
            if sub_category == "status":
                solved_on = ticket_updates.get(names.SOLVED_ON) or frappe.db.get_value(
                    "HD Ticket", ticket.name, names.SOLVED_ON
                )
                status_values = status_change_values(value, solved_on, now_datetime())
                ticket_updates.update(status_values)
                for fieldname, fieldvalue in status_values.items():
                    ticket.set(fieldname, fieldvalue)
            ticket.set(sub_category, value)

        elif category == "Requester" and value:
            if sub_category:
                _apply_requester_field(ticket, sub_category, value)
            else:
                # Without a field, the value is the ticket's requester email.
                pending.setdefault(ticket_key, {})["raised_by"] = value
                ticket.raised_by = value

        elif category == "Notify By" and value:
            _send_notification(ticket, action, is_automation)

        elif category and sub_category:
            logger.warning(f"Rule {rule.name}: unknown action category {category!r}; skipped")


def _note_tag_change(ticket: Document, updates: dict, tags: list[str], adding: bool) -> None:
    """Collect a tag action as a change for flush_pending to apply, and show it on the in-memory ticket.

    Only the change is written, against the tags stored at flush time, so a tag someone else wrote since this
    ticket was loaded is not removed. After a Set Tags action in the same run, the change edits that set.
    """
    if TAGS_SET_KEY in updates:
        wanted = updates[TAGS_SET_KEY]
        for tag in tags:
            if adding:
                wanted[tag.lower()] = tag
            else:
                wanted.pop(tag.lower(), None)
        ticket.set("_user_tags", tags_csv(wanted.values()))
        return

    added, removed = updates.setdefault(TAGS_ADDED_KEY, {}), updates.setdefault(TAGS_REMOVED_KEY, set())
    current = set(split_tags(ticket.get("_user_tags")))
    for tag in tags:
        if adding:
            added[tag.lower()] = tag
            removed.discard(tag.lower())
        else:
            added.pop(tag.lower(), None)
            removed.add(tag.lower())
    lowered = {tag.lower() for tag in current}
    shown = {tag for tag in current if tag.lower() not in removed}
    shown |= {tag for key, tag in added.items() if key not in lowered}
    ticket.set("_user_tags", tags_csv(shown))


def _note_tag_set(ticket: Document, updates: dict, tags: list[str]) -> None:
    """Collect a Set Tags action: the ticket ends up with exactly these tags.

    Earlier tag changes in the run are dropped, since the set replaces them. Which tags to remove is worked out
    against the tags stored at flush time, so a tag someone else wrote meanwhile is replaced too.
    """
    updates.pop(TAGS_ADDED_KEY, None)
    updates.pop(TAGS_REMOVED_KEY, None)
    updates[TAGS_SET_KEY] = {tag.lower(): tag for tag in tags}
    ticket.set("_user_tags", tags_csv(updates[TAGS_SET_KEY].values()))


def flush_pending(ticket: Document, pending: dict) -> None:
    """Write a run's collected changes.

    The ticket's fields are written by saving the ticket, so Helpdesk validates them and keeps what it derives
    from them (status category, resolution date, SLA hold time, activity, version history); an invalid value
    fails the run instead of the ticket's next save. The save runs as the system user (`as_rule_actor`). It
    starts no trigger pass during a trigger run (one is in flight); an automation's write does start one, as an
    agent's change would. Other records (a requester's
    customer or contact) are written with `frappe.db.set_value`. The assignee goes through assign_to so ToDo
    and `_assign` stay consistent; tags through `apply_tag_changes`.

    The ticket document passed in is brought up to date with what was written. The run may be part of that
    document's save, and the caller may save it again: Frappe saves an inbound mail's Communication twice, and
    each save saves the ticket it cached. With older values that second save would fail as stale (and the mail
    be lost) or write them back.
    """
    if not pending:
        return

    previous_flag = frappe.flags.get("hdx_rules_flushing")
    frappe.flags.hdx_rules_flushing = True
    try:
        for (doctype, name), fields in pending.items():
            fields = dict(fields)
            if doctype == "HD Ticket" and ASSIGNEE_KEY in fields:
                apply_assignee(ticket, fields.pop(ASSIGNEE_KEY))
            wanted = fields.pop(TAGS_SET_KEY, None)
            if wanted is not None:
                tags_changed = apply_tag_changes(doctype, name, add=wanted.values(), replace=True)
            else:
                tags_changed = apply_tag_changes(
                    doctype,
                    name,
                    add=fields.pop(TAGS_ADDED_KEY, {}).values(),
                    remove=fields.pop(TAGS_REMOVED_KEY, ()),
                )
            is_ticket = (doctype, str(name)) == (ticket.doctype, str(ticket.name))
            if is_ticket and fields:
                _save_ticket(ticket, fields)
            elif fields or tags_changed:
                fields.update(modified=now(), modified_by=frappe.session.user)
                frappe.db.set_value(doctype, name, fields, update_modified=False)
                if is_ticket:
                    ticket.modified, ticket.modified_by = fields["modified"], fields["modified_by"]
    finally:
        frappe.flags.hdx_rules_flushing = previous_flag


def _save_ticket(ticket: Document, fields: dict) -> None:
    saved = frappe.get_doc("HD Ticket", ticket.name)
    saved.update(fields)
    saved.flags.ignore_permissions = True
    with as_rule_actor():
        saved.save()
    for fieldname, value in saved.as_dict(no_child_table_fields=True).items():
        if not isinstance(value, list):
            ticket.set(fieldname, value)
    for fieldname in ("_assign", "_user_tags"):
        ticket.set(fieldname, saved.get(fieldname))


@contextmanager
def as_rule_actor() -> Iterator[None]:
    """Act as the system user for a rule's own write.

    A rule's actions belong to the rule, not to whoever's change ran it, and Helpdesk refuses some saves by a
    customer (a closed or rated portal ticket) that a rule must still make. Only the session user is swapped
    (frappe.set_user would also reset the request's form data and session), and the per-request permission
    object kept for the session user is restored with it.
    """
    session, user_perms = frappe.local.session, frappe.local.user_perms
    user = session.user
    session.user = "Administrator"
    frappe.local.user_perms = None
    try:
        yield
    finally:
        session.user = user
        frappe.local.user_perms = user_perms


def create_communication(
    subject: str,
    message: str,
    ticket: Document,
    recipients: list[str],
    ccs: list[str] | None = None,
    to_requester: bool | None = None,
    error_string: str | None = None,
) -> None:
    """Queue a rule's email from the support address, threaded onto the conversation.

    An email to the requester (`to_requester`, worked out from the addresses when not given) is also
    recorded on the ticket as an "Automated Message" Communication, which
    Helpdesk does not take for an agent's reply (no first response, no status change). An email to agents or
    teams only is not recorded there, as the customer sees every Communication on the ticket. Both are written
    in the rule run's transaction, so a run that rolls back leaves neither behind.

    `error_string` names the source in error log titles.
    """
    if not strip_html_tags(message or "").strip():
        return

    error_source = error_string or "Trigger"
    ccs = ccs or []
    sender_email, email_account = get_notification_sender()
    message_id = get_string_between("<", get_message_id(), ">")
    # As Helpdesk's reply_via_agent threads: onto the newest Communication with a Message-Id. Each rule email gets
    # its own, so the customer's reply threads onto it.
    in_reply_to = ticket._last_threadable_communication()
    if to_requester is None:
        to_requester = bool(ticket.raised_by) and ticket.raised_by.lower() in {
            address.lower() for address in [*recipients, *ccs]
        }

    comm = None
    if to_requester:
        comm = _rule_communication(ticket, subject, message, recipients, ccs, sender_email, email_account)
        comm.in_reply_to = in_reply_to
        try:
            # A rule's email goes out no matter who triggered it, a customer included.
            comm.insert(ignore_permissions=True)
        except Exception:
            frappe.log_error(
                title=f"{error_source}: failed to send notification",
                message=f"Ticket {ticket.name}\n\n{frappe.get_traceback()}",
                reference_doctype="HD Ticket",
                reference_name=ticket.name,
            )
            return

    message = ticket.parse_content(message)
    rendered_template: str | None = None
    email_content = frappe.db.get_single_value("HD Settings", "reply_via_agent_email_content")
    default_email_content = get_default_email_content("reply_via_agent")
    try:
        rendered_template = ticket._get_rendered_template(
            email_content,
            default_email_content,
            {"message": message, "ticket_url": ticket.portal_uri},
        )
    except Exception:
        # Helpdesk's email template is set by a manager; the plain message still goes out.
        frappe.log_error(
            title=f"{error_source}: email template failed to render",
            message=f"Ticket {ticket.name}\n\n{frappe.get_traceback()}",
            reference_doctype="HD Ticket",
            reference_name=ticket.name,
        )
        rendered_template = message
    try:
        frappe.sendmail(
            communication=comm.name if comm else None,
            expose_recipients="header",
            message=rendered_template,
            as_markdown=True,
            recipients=recipients,
            cc=ccs,
            reference_doctype="HD Ticket",
            reference_name=ticket.name,
            reply_to=sender_email,
            sender=sender_email,
            subject=subject,
            in_reply_to=in_reply_to,
            message_id=message_id,
        )
    except Exception:
        frappe.log_error(
            title=f"{error_source}: failed to send email notification",
            message=f"Ticket {ticket.name}\n\n{frappe.get_traceback()}",
            reference_doctype="HD Ticket",
            reference_name=ticket.name,
        )
        return
    if comm:
        # Saved only once a mail carrying it is queued, so an unsent email never becomes a reply's parent.
        comm.db_set("message_id", message_id)


def _rule_communication(
    ticket: Document,
    subject: str,
    message: str,
    recipients: list[str],
    ccs: list[str],
    sender_email: str | None,
    email_account: str | None,
) -> Document:
    comm = frappe.new_doc("Communication")
    comm.communication_type = "Automated Message"
    comm.communication_medium = "Email"
    comm.sent_or_received = "Sent"
    comm.subject = subject
    comm.content = message
    comm.reference_doctype = "HD Ticket"
    comm.reference_name = ticket.name
    comm.email_status = "Open"
    comm.status = "Linked"
    comm.recipients = ", ".join(recipients)
    comm.cc = ", ".join(ccs)
    if sender_email:
        comm.sender = sender_email
    if email_account:
        comm.email_account = email_account
    return comm


def get_notification_sender() -> tuple[str | None, str | None]:
    """`(sender_email, email_account)` for rule emails: the default outgoing Email Account.

    Never the agent whose save ran the rule: a customer's reply to that address would not reach the ticket.
    """
    result = frappe.db.get_value(
        "Email Account",
        {"default_outgoing": 1, "enable_outgoing": 1},
        ["email_id", "name"],
        as_dict=True,
        cache=True,
    )
    if result:
        return result.email_id, result.name

    return None, None


def _send_notification(ticket: Document, action: Document | frappe._dict, is_automation: bool = False) -> None:
    """Send the email of a Notify By action."""
    default_subject = f"Update on Ticket {ticket.name}"
    subject = apply_ctx(action.subject or default_subject, ticket, is_automation) or default_subject
    message = apply_ctx(action.message or "", ticket, is_automation)
    if not strip_html_tags(message).strip():
        return

    recipient_type = action.value
    sub_category = action.sub_category or "user_email"
    if is_automation and recipient_type == "Current User":
        return
    recipients, ccs = _resolve_recipients(ticket, recipient_type, sub_category)
    if not recipients:
        return

    create_communication(
        subject, message, ticket, recipients, ccs=ccs, error_string="Automation" if is_automation else "Trigger"
    )


def _resolve_recipients(ticket: Document, recipient_type: str, sub_category: str) -> tuple[list[str], list[str]]:
    """`(recipients, ccs)` for a Notify By action.

    With `team_email`, `recipient_type` is an HD Team, or `_assigned_team` for the ticket's team, and
    every member is emailed. With `user_email`, it is a recipient such as Requester or Assigned Agent, or
    otherwise an email address.
    """
    recipients = []
    ccs = []
    if sub_category == "team_email":
        team_name = ticket.agent_group if recipient_type == "_assigned_team" else recipient_type
        if not team_name:
            return recipients, ccs
        members = frappe.get_all("HD Team Member", filters={"parent": team_name}, pluck="user")
        return [email for member in members if member and (email := user_email(member))], ccs

    if recipient_type == "Requester":
        recipients = [ticket.raised_by] if ticket.raised_by else []
        return recipients, ccs

    # "Requester CCs" is accepted for rules created through the API.
    if recipient_type in ("Requester CC", "Requester CCs"):
        if ticket.raised_by:
            recipients.append(ticket.raised_by)

        # The CCs of the ticket's first communication.
        communications = frappe.get_all(
            "Communication",
            filters={"reference_doctype": "HD Ticket", "reference_name": str(ticket.name)},
            order_by="creation asc",
            fields=["name", "cc"],
            limit=1,
        )

        if communications:
            ccs = parse_cc_list(communications[0].cc)

        return recipients, ccs

    if recipient_type == "Assigned Agent":
        return sorted(parse_assignees(ticket)), ccs

    if recipient_type == "Current User":
        user = frappe.session.user
        email = user_email(user)
        recipients = [email] if email else []
        return recipients, ccs

    if recipient_type == "All Agents":
        agents = frappe.get_all("HD Agent", fields=["user"], filters={"is_active": 1})
        return [email for agent in agents if agent.user and (email := user_email(agent.user))], ccs

    if recipient_type:
        return [recipient_type], ccs

    return recipients, ccs


def parse_cc_list(emails: str | None) -> list[str]:
    return list(set(split_emails(emails)))


def _apply_requester_field(ticket: Document, sub_category: str, value: str) -> None:
    """Set a field on the ticket's HD Customer, or with a `contact.` prefix on its Contact.

    Skips (with a log entry) when the ticket has no such record or the field does not exist.
    """
    doctype, fieldname = split_requester_field(sub_category)
    record = ticket.get("contact" if doctype == "Contact" else "customer")

    if not record:
        frappe.log_error(
            title=f"Rules: no {doctype} linked to ticket",
            message=(
                f"A Requester action tried to set field '{fieldname}' on the linked {doctype} "
                f"but ticket {ticket.name} has none. Skipping action."
            ),
            reference_doctype="HD Ticket",
            reference_name=ticket.name,
        )
        return

    if not frappe.get_meta(doctype).has_field(fieldname):
        frappe.log_error(
            title=f"Rules: skipped invalid {doctype} field",
            message=(
                f"A Requester action on ticket {ticket.name} tried to set field '{fieldname}', which does not "
                f"exist on {doctype}. Remove this action or choose a valid field."
            ),
            reference_doctype="HD Ticket",
            reference_name=ticket.name,
        )
        return

    frappe.db.set_value(doctype, record, fieldname, value, update_modified=True)


def split_requester_field(field: str) -> tuple[str, str]:
    """`(doctype, fieldname)` of a Requester field: its Contact with a `contact.` prefix, else its HD Customer."""
    if field.startswith(CONTACT_PREFIX):
        return "Contact", field[len(CONTACT_PREFIX) :]
    return "HD Customer", field


def is_active_agent(user: str | None) -> bool:
    """Whether the user has an active HD Agent record, for the `(agent)` / `(end-user)` sentinels.

    Narrower than helpdesk.utils.is_agent, which also counts Administrator and users with only an agent role:
    mail is pulled as Administrator, and a customer's email must count as the end-user's change.
    """
    return bool(user) and user != "Guest" and bool(frappe.db.exists("HD Agent", {"user": user, "is_active": 1}))


def resolve_user_sentinel(expected: str) -> str | None:
    """Resolve `(agent)` / `(end-user)` to the session user's email when they are, or are not, an agent.

    None when the session user does not fit; any other value is returned as it is.
    """
    token = str(expected).strip().lower()
    if token not in ("(agent)", "(end-user)"):
        return expected

    user = frappe.session.user
    if is_active_agent(user) != (token == "(agent)"):
        return None
    return user_email(user)


def _apply_add_comment(ticket: Document, action: Document | frappe._dict, is_automation: bool = False) -> None:
    """Add an internal note with the action's message rendered against the ticket."""
    raw = action.message or ""
    if not raw:
        return

    content = apply_ctx(raw, ticket, is_automation)

    if not strip_html_tags(content).strip():
        return

    # The note is credited to the agent whose change ran the rule; a run a customer started is credited to the
    # system. Helpdesk only lets agents add notes, and a rule's note is the rule's, so it is written as the rule.
    author = frappe.session.user or "Administrator"
    if not is_agent(author):
        author = "Administrator"
    with as_rule_actor():
        ticket.add_comment(names.NOTE_TYPE, content, comment_email=author, comment_by=frappe.utils.get_fullname(author))


def user_email(user: str) -> str:
    """The user's email address, falling back to the user ID; empty for Guest."""
    if not user or user == "Guest":
        return ""
    return frappe.db.get_value("User", user, "email", cache=True) or user


def eval_communication_condition(ticket: Document, expected: str, communication: Document | None = None) -> bool:
    """Evaluate a `_communication` condition.

    `added`, `received` and `sent` match the Communication that started this run; `set` and `not set`
    test whether the ticket has a reply.
    """
    if expected in ["added", "received", "sent"]:
        # Compare as strings: link validation may have rewritten `reference_name` with another type.
        if (
            not communication
            or not communication.reference_name
            or communication.reference_doctype != "HD Ticket"
            or str(communication.reference_name) != str(ticket.name)
        ):
            return False
        if expected == "added":
            return True
        if expected == "received":
            return communication.sent_or_received == "Received"
        if expected == "sent":
            return communication.sent_or_received == "Sent"
    # The first Communication is the ticket's original message, so a second one means a reply has landed.
    has_comms = count_communications(ticket.name, up_to=2) > 1
    if expected == "set":
        return has_comms
    if expected == "not set":
        return not has_comms
    return False


def count_communications(ticket_name: str | int, up_to: int) -> int:
    """The ticket's Communications, counted up to `up_to`; the limit lets the database stop there."""
    Communication = frappe.qb.DocType("Communication")
    rows = (
        frappe.qb.from_(Communication)
        .select(Communication.name)
        .where(Communication.reference_doctype == "HD Ticket")
        .where(Communication.reference_name == str(ticket_name))
        .limit(up_to)
        .run()
    )
    return len(rows)


def eval_comment_condition(ticket: Document, expected: str, comment: Document | None = None) -> bool:
    """`added` matches the comment that started this run; `set` / `not set` test for any comment."""
    if expected == "added":
        return bool(comment and names.is_ticket_note(comment)) and str(comment.reference_name) == str(ticket.name)
    has_comments = (
        frappe.db.count(
            "Comment",
            {"reference_doctype": names.TICKET, "reference_name": ticket.name, "comment_type": names.NOTE_TYPE},
        )
        > 0
    )
    if expected == "set":
        return has_comments
    elif expected == "not set":
        return not has_comments
    return False


def assigned_users(ticket: Document | dict) -> list[str]:
    """The users in the ticket's `_assign`, Frappe's JSON list of assignees."""
    raw = ticket.get("_assign")
    if not raw:
        return []
    try:
        return list((json.loads(raw) if isinstance(raw, str) else raw) or [])
    except TypeError, ValueError:
        return []


def parse_assignees(ticket: Document | dict) -> set[str]:
    """Emails of the ticket's assignees."""
    return {email for user in assigned_users(ticket) if user and (email := user if "@" in user else user_email(user))}
