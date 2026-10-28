"""Endpoints the ticket page uses: the ticket's triage, and re-triage."""

import frappe
from frappe import _
from frappe.rate_limiter import rate_limit

from frappe_helpdesk_extended.ai_triage import settings
from frappe_helpdesk_extended.ai_triage.gate import is_agent_freeze_active, validate_ticket_not_awaiting_triage
from frappe_helpdesk_extended.ai_triage.triage import enqueue_triage, get_lock_seconds_remaining, mark_pending
from frappe_helpdesk_extended.common import names
from frappe_helpdesk_extended.common.permissions import is_agent

# Each re-triage is a paid model call.
RETRIAGE_LIMIT_PER_MINUTE = 30


@frappe.whitelist(methods=["GET"])
@frappe.read_only()
def get_ticket_triage(ticket: str | int) -> dict | None:
    """The ticket's AI fields under their short names, the last failed run's error and the freeze state.

    Returns None before the first triage.
    """
    if not ticket:
        frappe.throw(_("Ticket ID is required"))
    ticket = str(ticket)
    frappe.has_permission("HD Ticket", "read", ticket, throw=True)
    if not is_agent():
        return None

    fields = names.TRIAGE_TICKET_FIELDS
    row = frappe.db.get_value("HD Ticket", ticket, list(fields.values()), as_dict=True)
    if not row or not row[names.TRIAGE_STATUS]:
        return None
    result = frappe._dict({key: row[fieldname] for key, fieldname in fields.items()})
    result.ticket = ticket
    result.error = (
        frappe.db.get_value(names.TRIAGE_LOG, {"ticket": ticket}, "error", order_by="creation desc")
        if result.status == "Failed"
        else None
    )
    frozen = is_agent_freeze_active(ticket)
    result.awaiting_created_triggers = 1 if frozen else 0
    # The frontend schedules its own unlock timer from this.
    result.freeze_seconds_remaining = get_lock_seconds_remaining(ticket) if frozen else None
    return result


@frappe.whitelist(methods=["POST"])
@rate_limit(limit=RETRIAGE_LIMIT_PER_MINUTE, seconds=60)
def retriage_ticket(ticket: str | int) -> dict:
    """Mark the ticket's triage Pending and queue a new job."""
    if not ticket:
        frappe.throw(_("Ticket ID is required"))
    ticket = str(ticket)
    frappe.has_permission("HD Ticket", "write", ticket, throw=True)
    if not is_agent():
        frappe.throw(_("Only agents can re-triage a ticket."), frappe.PermissionError)
    if not settings.is_enabled():
        frappe.throw(_("AI triage is switched off in HDX Settings."))
    if frappe.db.get_value("HD Ticket", ticket, "status") == "Closed":
        frappe.throw(_("Cannot triage a closed ticket. Please reopen the ticket before triaging."))

    # A first triage still in flight owns the held "created" pass; resetting under it would race for that pass.
    validate_ticket_not_awaiting_triage(
        ticket, message="AI triage is already running on this ticket. Please wait for it to finish."
    )

    mark_pending(ticket)
    enqueue_triage(ticket)
    return {"status": "enqueued"}


def _options(doctype: str) -> list[dict]:
    """Enabled records as {label: title, value: name}, for pickers that store the name but show the title."""
    if not frappe.has_permission(doctype, "read"):
        return []
    rows = frappe.get_all(doctype, {"enabled": 1}, ["name", "title"], order_by="title asc")
    return [{"label": row.title or row.name, "value": row.name} for row in rows]


# Called by stock UniInput/TicketField through `url_method`, which POSTs; both verbs stay accepted.
@frappe.whitelist(methods=["GET", "POST"])
@frappe.read_only()
def get_intent_options() -> list[dict]:
    """Enabled intents as picker options, labelled by title."""
    return _options(names.TRIAGE_INTENT)


# Called by stock UniInput/TicketField through `url_method`, which POSTs; both verbs stay accepted.
@frappe.whitelist(methods=["GET", "POST"])
@frappe.read_only()
def get_sub_intent_options() -> list[dict]:
    """Enabled sub-intents as picker options, labelled by title."""
    return _options(names.TRIAGE_SUB_INTENT)
