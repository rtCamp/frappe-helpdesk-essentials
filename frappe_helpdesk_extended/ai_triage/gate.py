"""Holds a new ticket's "created" trigger pass until its triage settles, and freezes it for agents meanwhile.

The first Communication starts the "created" pass before the triage job has run, so conditions on the AI fields
could never match on creation. With `require_triage_before_triggers` on, rules hold that pass back through the
`hdx_defer_created_pass` hook (`defer_created_pass` below) and the triage job releases it with
`rules_bridge.run_deferred_created_pass`. While the pass is owed, agents cannot save the ticket, reply, comment or
apply macros until `lock_timeout_minutes` after creation. A daily sweep releases passes still owed after that
timeout without running them, so a lost job does not keep the ticket out of hourly automations.

Re-triage never holds the pass, so it does not freeze the ticket.
"""

import frappe
from frappe import _
from frappe.model.document import Document
from helpdesk.utils import is_agent

from frappe_helpdesk_extended.ai_triage import settings
from frappe_helpdesk_extended.ai_triage.settings import lock_timeout_minutes
from frappe_helpdesk_extended.ai_triage.triage import (
    enqueue_triage,
    has_lock_deadline_passed,
    log_dropped_created_pass,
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


def _freeze_bypassed(ticket_name: str | int, doc: Document | None = None) -> bool:
    """Whether this write skips the freeze.

    Exempt are the rules engine's own writes, writes made while the ticket itself is being inserted, the ticket
    save caused by a customer's incoming reply, and merges.
    """
    if frappe.flags.get("hdx_in_rules") or str(ticket_name) in local("hdx_triage_inserting", set):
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
    if _freeze_bypassed(ticket_name, doc) or not is_agent_freeze_active(ticket_name) or not is_agent():
        return
    frappe.throw(_(message or FREEZE_MESSAGE), title=_(FREEZE_TITLE), exc=frappe.ValidationError)


def ticket_after_insert(doc: Document, method: str | None = None) -> None:
    """Mark the ticket's triage Pending and queue its job (auto-triage on)."""
    local("hdx_triage_inserting", set).discard(str(doc.name))
    if not settings.is_auto_triage_armed():
        return
    # Set on the in-memory document too, so a later save of it in this request keeps Pending.
    doc.db_set(names.TRIAGE_STATUS, "Pending", update_modified=False)
    enqueue_triage(doc.name)


def ticket_before_validate(doc: Document, method: str | None = None) -> None:
    if not settings.is_enabled():
        return
    if doc.is_new():
        # Writes Helpdesk makes while it finishes this ticket's insert (its first Communication) are not
        # frozen. The name is set by now; until after_insert only this ticket is exempt.
        local("hdx_triage_inserting", set).add(str(doc.name))
        return
    validate_ticket_not_awaiting_triage(doc.name, doc=doc)


def ticket_on_trash(doc: Document, method: str | None = None) -> None:
    """Delete the ticket's triage log rows, whether AI triage is on or off."""
    # Deleting the ticket was already permitted; its log rows must not outlive it.
    frappe.db.delete(names.TRIAGE_LOG, {"ticket": str(doc.name)})


def communication_validate(doc: Document, method: str | None = None) -> None:
    """Agents' outgoing replies wait for triage; a customer's reply marks the ticket save it causes as exempt."""
    if doc.reference_doctype != "HD Ticket" or not doc.reference_name:
        return
    if doc.sent_or_received == "Received":
        local("hdx_triage_inbound", set).add(str(doc.reference_name))
        return
    if doc.sent_or_received == "Sent" and settings.is_enabled():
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


def release_expired_passes() -> None:
    """Release "created" passes still owed after the freeze timeout, without running them.

    Past the timeout the triage job is presumed lost, and an owed pass would keep the ticket out of hourly
    automations forever.
    """
    pending = frappe.get_all(
        "HD Ticket", {names.CREATED_PASS_PENDING: 1}, ["name", "creation"], order_by="creation asc"
    )
    released = 0
    timeout_minutes = lock_timeout_minutes()
    now = frappe.utils.now_datetime()
    for row in pending:
        deadline = frappe.utils.add_to_date(row.creation, minutes=timeout_minutes)
        if now > deadline and rules_bridge.run_deferred_created_pass(row.name, fire=False):
            log_dropped_created_pass(row.name, "its triage job did not finish")
            released += 1
    if released:
        # Scheduler job: persist the released passes before logging.
        frappe.db.commit()  # nosemgrep
        frappe.logger("hdx-ai-triage").info(f"Released {released} held created passes past the timeout")
