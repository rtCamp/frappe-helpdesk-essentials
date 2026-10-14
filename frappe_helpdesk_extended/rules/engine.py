"""Condition evaluation and actions shared by triggers and automations.

Condition and action JSON follow the contract in the README. Actions update the in-memory ticket at once,
so later triggers in the same run see each change; ticket field writes are collected in ``pending`` and
flushed once by the caller (``flush_pending``).
"""

import json
import re
from collections.abc import Callable, Iterable
from typing import Any

import frappe
from frappe import _

# frappe v16 split the public ``add`` (permission-checked) from ``_add(args, *, ignore_permissions)``;
# rules assign on behalf of the system, so they need the bypass.
from frappe.desk.form.assign_to import _add as assign_add
from frappe.desk.form.assign_to import clear as assign_clear
from frappe.email.email_body import get_message_id
from frappe.model.document import Document
from frappe.utils import cint, flt, get_string_between, now_datetime, split_emails, strip_html_tags
from helpdesk.helpdesk.doctype.hd_settings.helpers import get_default_email_content

from frappe_helpdesk_extended.common import names, registry
from frappe_helpdesk_extended.rules.jinja import (
    restricted_render_template,
    safe_fields,
    safe_ticket_dict,
    safe_user_dict,
)
from frappe_helpdesk_extended.rules.status import status_change_values

# Key in a ticket's pending writes that carries the new assignee (None = unassign); flush_pending applies it
# through assign_to rather than as a field.
ASSIGNEE_KEY = "__assignee__"

TICKET_MUTATION_DENYLIST = {
    # Maintained by the app on status changes; a direct write would bypass that logic.
    names.STATUS_CHANGED_ON,
    names.SOLVED_ON,
    names.DIRECT_CLOSED_ON,
    # Owned by the held "created" pass (common.rules_bridge).
    names.CREATED_PASS_PENDING,
    # Assignment goes through the `_assignee` action and assign_to.
    "_assign",
    # Locked once set; rule writes bypass document hooks, so deny here.
    "customer",
}

CONTACT_PREFIX = "contact."

_logger = frappe.logger("hdx-rules", max_size=5_000_000)


def is_leaf(item: Any) -> bool:
    """Check if an item is a leaf condition: [category, field, operator, value]."""
    if not isinstance(item, list):
        return False
    if len(item) == 4:
        return isinstance(item[0], str) and isinstance(item[1], str) and not isinstance(item[0], list)
    return False


def evaluate_conditions(
    ticket: Document,
    tree: list,
    event: str = "updated",
    before_doc: Document | frappe._dict | None = None,
    default_conjunction: str = "and",
    comment: Document | None = None,
    communication: Document | None = None,
    leaf_evaluator: Callable[..., bool] | None = None,
) -> bool:
    """
    Evaluate a condition tree against a ticket using a provided `leaf_evaluator`.

    `leaf_evaluator(ticket, condition, **kwargs) -> bool` is called for leaf nodes.
    """
    if not tree:
        return True

    stack = [tree]
    post_order = []
    while stack:
        node = stack.pop()
        post_order.append(node)
        for el in node:
            if isinstance(el, list) and not is_leaf(el):
                stack.append(el)

    cache: dict[int, bool] = {}
    for node in reversed(post_order):
        conjunction = default_conjunction
        results = []
        for el in node:
            if isinstance(el, str):
                conjunction = el
            elif isinstance(el, list):
                if is_leaf(el):
                    if leaf_evaluator is None:
                        # No evaluator provided; treat leaf as True
                        results.append(True)
                    else:
                        results.append(
                            leaf_evaluator(
                                ticket,
                                el,
                                event=event,
                                before_doc=before_doc,
                                comment=comment,
                                communication=communication,
                            )
                        )
                else:
                    results.append(cache.get(id(el), True))
        cache[id(node)] = (any(results) if conjunction == "or" else all(results)) if results else True

    return cache.get(id(tree), True)


def compare(
    actual: str,
    operator: str,
    expected: Any,
    before_actual: str | None = None,
    doctype: str | None = None,
    fieldname: str | None = None,
) -> bool:
    """Compare a field value against an expected value using the given operator."""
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
        pattern = re.escape(str(expected)).replace(r"\%", ".*")
        result = bool(re.search(pattern, actual, re.IGNORECASE))
        return result if operator == "like" else not result
    elif operator == "between":
        if isinstance(expected, list | tuple) and len(expected) == 2:
            from_val, to_val = str(expected[0]), str(expected[1])
        else:
            parts = str(expected).split(",")
            from_val = parts[0].strip() if parts else ""
            to_val = parts[1].strip() if len(parts) > 1 else ""
        return from_val <= actual <= to_val
    elif operator == "==":
        if field_type == "Check":
            if expected == "Yes" and cint(actual) == 1:
                return True
            elif expected == "No" and cint(actual) == 0:
                return True
            return False
        if field_type == "Float":
            try:
                return flt(actual) == flt(expected)
            except ValueError, TypeError:
                return False
        return actual.lower() == str(expected).lower()
    elif operator == "!=":
        return actual.lower() != str(expected).lower()
    elif operator in ("<", ">", "<=", ">="):
        try:
            a = flt(actual)
            e = flt(expected)
        except ValueError, TypeError:
            a, e = actual, str(expected)
        if operator == "<":
            return a < e
        elif operator == ">":
            return a > e
        elif operator == "<=":
            return a <= e
        elif operator == ">=":
            return a >= e

    return False


def get_base_context() -> dict[str, dict[str, str]]:
    """Empty user and customer dicts, built once per request from the current meta."""
    base = getattr(frappe.local, "hdx_rules_base_ctx", None)
    if base is None:
        user_fields = safe_fields("User")
        customer_fields = [f.fieldname for f in frappe.get_meta("HD Customer").fields if f.fieldname]
        base = frappe.local.hdx_rules_base_ctx = {
            "empty_user": {user_field: "" for user_field in user_fields},
            "empty_customer": {k: "" for k in customer_fields},
        }
    return base


def apply_ctx(raw: str, ticket: Document | dict, is_automation: bool = False) -> str:
    """Render a Jinja template against a ticket using Frappe's renderer.

    Falls back to returning the raw string on failure.
    """
    if not raw or ("{" not in raw and "%" not in raw):
        return raw

    base_ctx = get_base_context()

    customer_ctx = base_ctx["empty_customer"]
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
        user = frappe.session.user
        user_ctx = safe_user_dict(user) if user else base_ctx["empty_user"]
        template_ctx["current_user"] = user_ctx

    try:
        return restricted_render_template(raw, template_ctx)
    except Exception:
        return raw


def eval_tags_condition(ticket: Document, operator: str, expected: str | list[str]) -> bool:
    """Evaluate a tags condition against a ticket.

    ``expected`` is a comma-separated string of tag names.
    - ``in``     : ticket has at least one of the specified tags
    - ``not in`` : ticket has none of the specified tags
    """
    raw = ticket.get("_user_tags") or ""
    ticket_tags = {t.strip() for t in raw.split(",") if t.strip()}

    if isinstance(expected, list):
        expected_tags = {t.strip() for t in expected if str(t).strip()}
    else:
        expected_tags = {t.strip() for t in str(expected).split(",") if t.strip()}

    if not expected_tags:
        return True

    if operator == "in":
        return bool(expected_tags & ticket_tags)
    if operator == "not in":
        return not bool(expected_tags & ticket_tags)
    return False


def resolve_assignee_sentinel(ticket: Document, value: str) -> str | None:
    """Resolve assignee sentinel tokens to a concrete user email."""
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
    """Replace the ticket's assignees with ``value``, or unassign everyone, through Helpdesk's assign_to."""
    try:
        # Rule actions are configured by managers and run whoever saved the ticket.
        assign_clear("HD Ticket", ticket.name, ignore_permissions=True)
        if value and value != "-":
            assign_add({"doctype": "HD Ticket", "name": ticket.name, "assign_to": [value]}, ignore_permissions=True)
    except Exception:
        frappe.log_error(
            title=f"Trigger / Automation: failed to assign user '{value}' to ticket {ticket.name}",
            message=frappe.get_traceback(),
        )


def apply_actions(
    ticket: Document,
    doc: Document | frappe._dict,
    ordered_actions: Iterable[Document | frappe._dict],
    is_automation: bool = False,
    pending: dict | None = None,
) -> None:
    """Apply all action rows from the rule to the ticket.

    Updates the in-memory ticket immediately so subsequent triggers in the same
    cycle see each change. Ticket field writes are accumulated in ``pending``
    (keyed by ``(doctype, record_name)``) and flushed by the caller in one batch.
    """
    from frappe_helpdesk_extended.rules.tags import ensure_tag_master, tags_csv

    if pending is None:
        pending = {}
    ticket_key = ("HD Ticket", ticket.name)

    for action in ordered_actions:
        category = action.category
        sub_category = action.sub_category
        value = action.value

        if category == "Ticket" and sub_category == "_add_tags":
            tag_list = [t.strip() for t in (value or "").split(",") if t.strip()]
            for tag in tag_list:
                ensure_tag_master(tag)
            current = {t.strip() for t in (ticket.get("_user_tags") or "").split(",") if t.strip()}
            new_val = tags_csv(current | set(tag_list))
            ticket.set("_user_tags", new_val)
            pending.setdefault(ticket_key, {})["_user_tags"] = new_val

        elif category == "Ticket" and sub_category == "_remove_tags":
            removal = {t.strip().lower() for t in (value or "").split(",") if t.strip()}
            current = {t.strip() for t in (ticket.get("_user_tags") or "").split(",") if t.strip()}
            new_val = tags_csv(t for t in current if t.lower() not in removal)
            ticket.set("_user_tags", new_val)
            pending.setdefault(ticket_key, {})["_user_tags"] = new_val

        elif category == "Ticket" and sub_category == "_assignee":
            pending.setdefault(ticket_key, {})[ASSIGNEE_KEY] = compute_assignee(ticket, value)

        elif category == "Ticket" and sub_category == "_add_comment":
            _apply_add_comment(ticket, action)

        elif category == "Ticket" and sub_category == "_autoreply":
            # Autoreply: send email to requester using system sender and default subject
            raw = action.message or ""

            if not raw:
                continue

            content = apply_ctx(raw, ticket, is_automation=is_automation)  # nosemgrep

            if not strip_html_tags(content).strip():
                continue

            subject = f"Re: {ticket.subject}"
            sender_email, email_account = get_notification_sender(True)
            recipients = [ticket.raised_by]
            if recipients[0] == "Administrator":
                admin_email = frappe.get_value("User", "Administrator", "email")
                recipients = [admin_email]

            create_communication(
                subject,
                content,
                ticket,
                recipients,
                sender_email=sender_email,
                email_account=email_account,
                error_string="Automation" if is_automation else "Trigger",
            )

        elif category == "Ticket" and sub_category:
            if not ticket.meta.has_field(sub_category):
                frappe.log_error(
                    title=f"Rules: skipped invalid field '{sub_category}' on ticket {ticket.name}",
                    message=(
                        f"Rule '{doc.name}' action tried to set field '{sub_category}' "
                        f"which does not exist on HD Ticket. "
                        f"Remove this action or choose a valid field."
                    ),
                )
                continue
            if sub_category in TICKET_MUTATION_DENYLIST:
                frappe.log_error(
                    title=f"Rules: blocked write to protected field '{sub_category}' on ticket {ticket.name}",
                    message=(
                        f"Rule '{doc.name}' action tried to set protected field '{sub_category}' "
                        f"which is managed automatically. Remove this action."
                    ),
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
                # Legacy behaviour: set the requester email on the ticket
                pending.setdefault(ticket_key, {})["raised_by"] = value
                ticket.raised_by = value

        elif category == "Notify By" and value:
            _send_notification(ticket, action)

        elif category and sub_category:
            handler = registry.rule_action(category)
            if handler:
                frappe.get_attr(handler["apply"])(
                    ticket, action, frappe._dict(rule=doc, is_automation=is_automation, pending=pending)
                )
            else:
                _logger.warning(f"Rule {doc.name}: no handler for action category {category!r}; skipped")


def flush_pending(
    ticket: Document, pending: dict, source: str, event: str | None = None, fired: Iterable[str] = ()
) -> None:
    """Write a run's accumulated changes, then tell `hdx_on_rules_applied` handlers what changed.

    Writes go through ``frappe.db.set_value`` (no document hooks, as in a rule run nothing should re-enter
    the ticket's save path); the assignee goes through assign_to so ToDo and `_assign` stay consistent.
    """
    if not pending:
        return
    ticket_fields = pending.get(("HD Ticket", ticket.name), {})
    previous = {}
    plain_fields = [f for f in ticket_fields if f != ASSIGNEE_KEY]
    if plain_fields:
        previous = frappe.db.get_value("HD Ticket", ticket.name, plain_fields, as_dict=True) or {}

    from frappe_helpdesk_extended.rules.tags import sync_tag_links

    previous_flag = frappe.flags.get("hdx_rules_flushing")
    frappe.flags.hdx_rules_flushing = True
    try:
        for (doctype, name), fields in pending.items():
            fields = dict(fields)
            if doctype == "HD Ticket" and ASSIGNEE_KEY in fields:
                apply_assignee(ticket, fields.pop(ASSIGNEE_KEY))
            if fields:
                frappe.db.set_value(doctype, name, fields, update_modified=True)
            if "_user_tags" in fields:
                sync_tag_links(doctype, name, (fields["_user_tags"] or "").split(","))
    finally:
        frappe.flags.hdx_rules_flushing = previous_flag

    changes = {key: dict(fields) for key, fields in pending.items()}
    if ASSIGNEE_KEY in changes.get(("HD Ticket", ticket.name), {}):
        value = changes[("HD Ticket", ticket.name)].pop(ASSIGNEE_KEY)
        changes[("HD Ticket", ticket.name)]["_assignee"] = [value] if value else []
    registry.on_rules_applied(ticket, source=source, event=event, fired=list(fired), changes=changes, previous=previous)


def create_communication(
    subject: str,
    message: str,
    ticket: Document,
    recipients: list[str],
    ccs: list[str] | None = None,
    sender_email: str | None = None,
    email_account: str | None = None,
    deferred: bool = True,
    error_string: str | None = None,
) -> None:
    if not strip_html_tags(message or "").strip():
        return

    conditional_error_string = "Trigger"
    if error_string:
        conditional_error_string = error_string

    ccs = [] if ccs is None else ccs
    comm = frappe.new_doc("Communication")
    comm.communication_type = "Communication"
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
    # As Helpdesk's reply_via_agent: thread onto the newest communication that carries a Message-Id (a portal
    # reply has none), and give this email its own id so the customer's reply threads onto it.
    comm.in_reply_to = _last_threadable_communication(ticket.name)
    message_id = get_string_between("<", get_message_id(), ">")
    try:
        if deferred:
            # The deferred row is written later and cannot be updated after the send, so it carries the id now.
            comm.message_id = message_id
            comm.deferred_insert()
        else:
            # A rule's email goes out whoever triggered it, a customer included.
            comm.insert(ignore_permissions=True)
    except Exception:
        frappe.log_error(
            title=_("{0}: failed to send notification for ticket {1}").format(conditional_error_string, ticket.name),
            message=frappe.get_traceback(),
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
        rendered_template = message
    try:
        frappe.sendmail(
            communication=comm.name,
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
            in_reply_to=comm.in_reply_to,
            message_id=message_id,
        )
    except Exception:
        frappe.log_error(
            title=_("{0}: failed to send email notification for ticket {1}").format(
                conditional_error_string, ticket.name
            ),
            message=frappe.get_traceback(),
        )
        return
    if not deferred:
        # Saved only once a mail carrying it is queued, so an unsent email never becomes a reply's parent.
        comm.db_set("message_id", message_id)


def _last_threadable_communication(ticket_name: str | int) -> str | None:
    """The newest communication on the ticket with a Message-Id; frappe builds In-Reply-To from it."""
    return frappe.db.get_value(
        "Communication",
        {"reference_doctype": "HD Ticket", "reference_name": str(ticket_name), "message_id": ["is", "set"]},
        "name",
        order_by="creation desc",
    )


def get_notification_sender(return_system_default: bool = False) -> tuple[str | None, str | None]:
    """Return (sender_email, email_account_name) for notification emails.

    If the current user is an active agent their email is used as the sender.
    Otherwise falls back to the default outgoing email account.
    """
    user = frappe.session.user
    is_agent = frappe.db.exists("HD Agent", {"user": user, "is_active": 1})

    if is_agent and not return_system_default:
        email = user_email(user)
        if email:
            return email, None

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


def _send_notification(ticket: Document, action: Document | frappe._dict) -> None:
    """Send an email notification for a Notify By action."""

    raw_subject = action.subject or f"Update on Ticket {ticket.name}"
    raw_message = action.message or ""

    subject = apply_ctx(raw_subject, ticket)
    message = apply_ctx(raw_message, ticket)

    recipient_type = action.value
    sub_category = action.sub_category or "user_email"
    recipients, ccs = _resolve_recipients(ticket, recipient_type, sub_category)
    if not recipients:
        return

    sender_email, email_account = get_notification_sender()

    create_communication(
        subject, message, ticket, recipients, ccs=ccs, sender_email=sender_email, email_account=email_account
    )


def _resolve_recipients(
    ticket: Document, recipient_type: str, sub_category: str = "user_email"
) -> tuple[list[str], list[str]]:
    """Return a list of email addresses for the given recipient type and sub_category.

    sub_category can be:
    - ``"user_email"`` (default): resolves sentinels like Requester, Assigned Agent, etc.,
      or falls back to treating recipient_type as a raw email address.
    - ``"team_email"``: resolves ``_assigned_team`` to the ticket's current team, or
      treats recipient_type as a named HD Team and emails all its members.
    """
    recipients = []
    ccs = []
    if sub_category == "team_email":
        team_name = ticket.agent_group if recipient_type == "_assigned_team" else recipient_type
        if not team_name:
            return recipients, ccs
        members = frappe.get_all("HD Team Member", filters={"parent": team_name}, pluck="user")
        return [e for u in members if u and (e := user_email(u))], ccs

    # --- user_email (default) ---
    if recipient_type == "Requester":
        recipients = [ticket.raised_by] if ticket.raised_by else []
        return recipients, ccs

    if recipient_type == "Requester CC" or recipient_type == "Requester CCs":
        if ticket.raised_by:
            recipients.append(ticket.raised_by)

        # Find the earliest communication for the ticket and include its CCs
        communications = frappe.get_all(
            "Communication",
            filters={"reference_doctype": "HD Ticket", "reference_name": str(ticket.name)},
            order_by="creation asc",
            fields=["name", "cc"],
            limit=1,
        )

        if communications:
            ccs = parse_cc_list(communications[0].cc) if communications[0].cc else []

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
        return [e for a in agents if a.user and (e := user_email(a.user))], ccs

    if recipient_type:
        return [recipient_type], ccs

    return recipients, ccs


def parse_cc_list(emails: str) -> list[str]:
    cc_list = split_emails(emails) if isinstance(emails, str) else (emails or [])
    return [email for email in set(cc_list) if email]


def _apply_requester_field(ticket: Document, sub_category: str, value: str) -> None:
    """Set a field on the ticket's HD Customer, or with a ``contact.`` prefix on its Contact.

    Skips (with a log entry) when the ticket has no such record or the field does not exist.
    """
    if sub_category.startswith(CONTACT_PREFIX):
        doctype, record, fieldname = "Contact", ticket.get("contact"), sub_category[len(CONTACT_PREFIX) :]
    else:
        doctype, record, fieldname = "HD Customer", ticket.get("customer"), sub_category

    if not record:
        frappe.log_error(
            title=f"Rules: no {doctype} linked to ticket {ticket.name}",
            message=(
                f"A Requester action tried to set field '{fieldname}' on the linked {doctype} "
                f"but ticket {ticket.name} has none. Skipping action."
            ),
        )
        return

    if not frappe.get_meta(doctype).has_field(fieldname):
        frappe.log_error(
            title=f"Rules: skipped invalid {doctype} field '{fieldname}' on ticket {ticket.name}",
            message=(
                f"A Requester action tried to set field '{fieldname}' which does not exist on {doctype}. "
                f"Remove this action or choose a valid field."
            ),
        )
        return

    frappe.db.set_value(doctype, record, fieldname, value, update_modified=True)


def resolve_user_sentinel(expected: str, return_email: bool = True) -> str | None:
    """Resolve (agent) / (end-user) sentinels to either an email or a User ID.

    By default this returns an email address. If `return_email` is False it
    returns the raw User doctype name.
    """
    token = str(expected).strip().lower()
    user = frappe.session.user

    if token == "(agent)":
        is_agent = frappe.db.exists("HD Agent", {"user": user, "is_active": 1})
        if not is_agent:
            return None
        return user_email(user) if return_email else user

    if token == "(end-user)":
        is_agent = frappe.db.exists("HD Agent", {"user": user, "is_active": 1})
        if is_agent:
            return None
        return user_email(user) if return_email else user

    return expected


def _apply_add_comment(ticket: Document, action: Document | frappe._dict, is_automation: bool = False) -> None:
    """Create an HD Ticket Comment from a rule action.

    ``action.message`` is a Jinja template rendered against the ticket.
    """
    raw = action.message or ""
    if not raw:
        return

    content = apply_ctx(raw, ticket, is_automation=is_automation)

    if not strip_html_tags(content).strip():
        return

    comment = frappe.new_doc("HD Ticket Comment")
    comment.reference_ticket = ticket.name
    comment.content = content
    comment.commented_by = frappe.session.user or "Administrator"
    comment.is_pinned = 0
    # A rule's internal note is added whoever triggered it, a customer included.
    comment.insert(ignore_permissions=True)


def user_email(user: str) -> str:
    """Return the email address for a given user ID."""
    if not user or user == "Guest":
        return ""
    return frappe.db.get_value("User", user, "email", cache=True) or user


def get_user(email: str) -> str | None:
    user = frappe.db.get_value("User", {"email": email}, "name", cache=True)
    if user:
        return user

    return None


def eval_communication_condition(ticket: Document, expected: str, communication: Document | None = None) -> bool:
    if expected in ["added", "received", "sent"]:
        # Compare as strings: link validation may have rewritten ``reference_name`` with another type.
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
    # Bounded exists check: we only need to know whether ≥ 2 Communications
    # exist (the first is the system-created original, so ≥ 2 means a reply
    # has landed). LIMIT 2 lets MySQL stop after the second row instead of
    # full-counting the table.
    Communication = frappe.qb.DocType("Communication")
    rows = (
        frappe.qb.from_(Communication)
        .select(Communication.name)
        .where(Communication.reference_doctype == "HD Ticket")
        .where(Communication.reference_name == str(ticket.name))
        .limit(2)
        .run()
    )
    has_comms = len(rows) > 1
    if expected == "set":
        return has_comms
    if expected == "not set":
        return not has_comms
    return False


def eval_comment_condition(ticket: Document, expected: str, comment: Document | None = None) -> bool:
    """Check if a ticket has any internal notes (HD Ticket Comment) via "is set" / "is not set"."""
    if expected == "added":
        return bool(comment and comment.reference_ticket) and str(comment.reference_ticket) == str(ticket.name)
    has_comments = frappe.db.count("HD Ticket Comment", {"reference_ticket": ticket.name}) > 0
    if expected == "set":
        return has_comments
    elif expected == "not set":
        return not has_comments
    return False


def parse_assignees(ticket: Document | dict | None) -> set[str]:
    """Emails of the ticket's assignees, from Helpdesk's `_assign` (a JSON list of users)."""
    if ticket is None:
        return set()
    raw = ticket.get("_assign", None)
    if not raw:
        return set()
    try:
        users = json.loads(raw) if isinstance(raw, str) else list(raw)
    except TypeError, ValueError:
        return set()
    return {email for user in users or [] if user and (email := user if "@" in user else user_email(user))}
