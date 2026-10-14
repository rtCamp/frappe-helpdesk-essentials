"""Endpoints the ticket page uses: the ticket's triage, and re-triage."""

import frappe
from frappe import _

from frappe_helpdesk_extended.ai_triage import settings
from frappe_helpdesk_extended.ai_triage.gate import is_agent_freeze_active, validate_ticket_not_awaiting_triage
from frappe_helpdesk_extended.ai_triage.triage import enqueue_triage, get_lock_seconds_remaining, triage_name_for
from frappe_helpdesk_extended.common import names


@frappe.whitelist(methods=["GET"])
@frappe.read_only()
def get_ticket_triage(ticket: str | int) -> dict | None:
    """The ticket's triage row, with intent and sub-intent titles, the sentiment icon and the freeze state."""
    if not ticket:
        frappe.throw(_("Ticket ID is required"))
    ticket = str(ticket)
    frappe.has_permission("HD Ticket", "read", ticket, throw=True)

    triage_name = triage_name_for(ticket)
    if not triage_name:
        return None

    triage = frappe.get_doc(names.TICKET_TRIAGE, triage_name)
    result = triage.as_dict()
    result["intent_title"] = (
        frappe.db.get_value(names.TRIAGE_INTENT, triage.intent, "title") if triage.intent else None
    ) or triage.intent
    result["sub_intent_title"] = (
        frappe.db.get_value(names.TRIAGE_SUB_INTENT, triage.sub_intent, "title") if triage.sub_intent else None
    ) or triage.sub_intent
    result["sentiment_icon"] = (
        frappe.db.get_value(names.TRIAGE_SENTIMENT, triage.sentiment, "icon") if triage.sentiment else ""
    ) or ""
    frozen = is_agent_freeze_active(ticket)
    result["awaiting_created_triggers"] = 1 if frozen else 0
    # lets the frontend schedule its own unlock timer
    result["freeze_seconds_remaining"] = get_lock_seconds_remaining(ticket) if frozen else None
    return result


@frappe.whitelist(methods=["POST"])
def retriage_ticket(ticket: str | int) -> dict:
    """Reset the ticket's triage to Pending and queue a new job."""
    if not ticket:
        frappe.throw(_("Ticket ID is required"))
    ticket = str(ticket)
    frappe.has_permission("HD Ticket", "write", ticket, throw=True)
    if not settings.is_enabled():
        frappe.throw(_("AI triage is switched off in HDX Settings."))

    # A first triage still in flight owns the held "created" pass; resetting under it would race for that pass.
    validate_ticket_not_awaiting_triage(
        ticket, message="AI triage is already running on this ticket. Please wait for it to finish."
    )

    triage_name = triage_name_for(ticket)
    if triage_name:
        frappe.db.set_value(names.TICKET_TRIAGE, triage_name, {"status": "Pending", "error": ""})
    else:
        # The caller passed the ticket write check above; the triage row is system-owned bookkeeping.
        frappe.get_doc({"doctype": names.TICKET_TRIAGE, "ticket": ticket, "status": "Pending"}).insert(
            ignore_permissions=True
        )
    enqueue_triage(ticket)
    return {"status": "enqueued"}


def _options(doctype: str) -> list[dict]:
    """Enabled records as {label: title, value: name}, for pickers that store the name but show the title."""
    if not frappe.has_permission(doctype, "read"):
        return []
    rows = frappe.get_all(doctype, {"enabled": 1}, ["name", "title"], order_by="title asc")
    return [{"label": r.title or r.name, "value": r.name} for r in rows]


# Called by stock UniInput/TicketField through `url_method`, which POSTs; both verbs stay accepted.
@frappe.whitelist(methods=["GET", "POST"])
@frappe.read_only()
def get_intent_options() -> list[dict]:
    return _options(names.TRIAGE_INTENT)


# Called by stock UniInput/TicketField through `url_method`, which POSTs; both verbs stay accepted.
@frappe.whitelist(methods=["GET", "POST"])
@frappe.read_only()
def get_sub_intent_options() -> list[dict]:
    return _options(names.TRIAGE_SUB_INTENT)
