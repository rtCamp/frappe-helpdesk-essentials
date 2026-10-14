"""Holds a new ticket's "created" trigger pass until its triage settles, and freezes it for agents meanwhile.

The first Communication starts the "created" pass before the triage row exists, so "AI Triage" conditions could
never match on creation. With `require_triage_before_triggers` on, rules hold that pass back
(`hdx_defer_created_pass` → `defer_created_pass` below) and the triage job releases it
(`rules_bridge.run_deferred_created_pass`). While it is owed, agents cannot save the ticket, reply, comment or
apply macros, until `lock_timeout_minutes` after creation. A daily sweep releases passes still owed after that
timeout (without running them), so a lost job does not keep the ticket out of hourly automations.

Re-triage never holds the pass, so it does not freeze the ticket.
"""

import frappe
from frappe import _
from frappe.model.document import Document
from helpdesk.utils import is_agent

from frappe_helpdesk_extended.ai_triage import settings
from frappe_helpdesk_extended.ai_triage.triage import (
    enqueue_triage,
    get_lock_deadline,
    has_lock_deadline_passed,
    triage_name_for,
)
from frappe_helpdesk_extended.common import names, rules_bridge
from frappe_helpdesk_extended.common.local import local

FREEZE_MESSAGE = "AI triage is still running on this ticket. Please wait a moment and try again."
FREEZE_TITLE = "Ticket is being triaged"


def defer_created_pass(ticket: Document) -> bool:
    """`hdx_defer_created_pass`: hold the "created" pass when triage must run first."""
    return settings.is_gate_armed()


def is_agent_freeze_active(ticket_name: str | int) -> bool:
    """The created pass is owed and the timeout has not passed."""
    if not rules_bridge.is_created_pass_pending(ticket_name):
        return False
    return not has_lock_deadline_passed(ticket_name)


def _freeze_bypassed(doc: Document | None = None) -> bool:
    """Writes the freeze never blocks: the rules engine's own, the ticket's insert, the ticket save a customer's
    incoming reply causes, and merges."""
    if frappe.flags.get("hdx_in_rules") or local("hdx_triage_inserting", set):
        return True
    if doc is None:
        return False
    return bool(
        doc.flags.get("in_insert")
        or doc.flags.get("ignore_validate_closed")
        or (doc.doctype == "HD Ticket" and str(doc.name) in local("hdx_triage_inbound", set))
    )


def validate_ticket_not_awaiting_triage(
    ticket_name: str | int, doc: Document | None = None, message: str | None = None
) -> None:
    """Refuse an agent's change while the ticket is frozen. Customers and system writes always pass."""
    if _freeze_bypassed(doc) or not is_agent_freeze_active(ticket_name) or not is_agent():
        return
    frappe.throw(_(message or FREEZE_MESSAGE), title=_(FREEZE_TITLE), exc=frappe.ValidationError)


# Doc events -------------------------------------------------------------------


def ticket_before_insert(doc: Document, method: str | None = None) -> None:
    """Mark the insert request, so writes made while Helpdesk finishes the insert are not frozen."""
    if settings.is_enabled():
        local("hdx_triage_inserting", set).add(id(doc))


def ticket_after_insert(doc: Document, method: str | None = None) -> None:
    """Create the Pending triage row and queue its job (auto-triage on)."""
    local("hdx_triage_inserting", set).discard(id(doc))
    if not settings.is_auto_triage_armed():
        return
    if not triage_name_for(doc.name):
        # Whoever created the ticket (a customer, an email pull) gets its system-owned triage row too.
        frappe.get_doc({"doctype": names.TICKET_TRIAGE, "ticket": doc.name, "status": "Pending"}).insert(
            ignore_permissions=True
        )
    enqueue_triage(doc.name)


def ticket_before_validate(doc: Document, method: str | None = None) -> None:
    if doc.is_new() or not settings.is_enabled():
        return
    validate_ticket_not_awaiting_triage(doc.name, doc=doc)


def ticket_on_trash(doc: Document, method: str | None = None) -> None:
    """Always, AI on or off: a ticket's triage row goes with it."""
    for name in frappe.get_all(names.TICKET_TRIAGE, {"ticket": doc.name}, pluck="name"):
        # Deleting the ticket was already permitted; its triage row must not outlive it.
        frappe.delete_doc(names.TICKET_TRIAGE, name, ignore_permissions=True, force=True)


def communication_validate(doc: Document, method: str | None = None) -> None:
    """Agents' outgoing replies wait for triage; a customer's reply marks the ticket save it causes as exempt."""
    if doc.reference_doctype == "HD Ticket" and doc.reference_name and doc.sent_or_received == "Received":
        local("hdx_triage_inbound", set).add(str(doc.reference_name))
        return
    if (
        doc.reference_doctype == "HD Ticket"
        and doc.reference_name
        and doc.sent_or_received == "Sent"
        and settings.is_enabled()
    ):
        validate_ticket_not_awaiting_triage(
            doc.reference_name,
            message="AI triage is still running on this ticket. Please wait a moment before replying.",
        )


def comment_before_insert(doc: Document, method: str | None = None) -> None:
    """Agents' comments wait for triage."""
    if doc.reference_ticket and settings.is_enabled() and not doc.flags.get("ignore_validate_closed"):
        validate_ticket_not_awaiting_triage(
            doc.reference_ticket,
            message="AI triage is still running on this ticket. Please wait a moment before commenting.",
        )


# Sweep ------------------------------------------------------------------------


def release_expired_passes() -> None:
    """Daily: release "created" passes still owed after the freeze timeout, without running them.

    The pass is owed only while triage was expected to settle; past the timeout the job is presumed lost, and an
    owed pass would keep the ticket out of hourly automations forever.
    """
    pending = frappe.get_all(
        "HD Ticket", {names.CREATED_PASS_PENDING: 1}, ["name", "creation"], order_by="creation asc"
    )
    released = 0
    for row in pending:
        deadline = get_lock_deadline(row.name)
        if deadline and frappe.utils.now_datetime() > deadline:
            if rules_bridge.run_deferred_created_pass(row.name, fire=False):
                released += 1
    if released:
        frappe.db.commit()  # nosemgrep
        frappe.logger("hdx-ai-triage").info(f"Released {released} held created passes past the timeout")
