"""Block macros on a ticket while its AI triage is pending."""

import frappe
from frappe import _
from frappe.model.document import Document

from frappe_helpdesk_extended.ai_triage import settings
from frappe_helpdesk_extended.ai_triage.gate import validate_ticket_not_awaiting_triage
from frappe_helpdesk_extended.common import names


def before_apply(
    ticket: Document,
    *,
    macro: Document | None = None,
    field_updates: list[dict] | None = None,
    source: str = "macro",
) -> None:
    """`hdx_macro_before_apply`: refuse a macro while the ticket is frozen for triage.

    With `block_macros_while_pending`, also refuse it while any triage of the ticket, a re-triage included, is
    still Pending.
    """
    if not settings.is_enabled():
        return
    validate_ticket_not_awaiting_triage(
        ticket.name, message="AI triage is still running on this ticket. Please wait a moment before applying a macro."
    )
    if settings.blocks_macros_while_pending() and (
        frappe.db.get_value("HD Ticket", str(ticket.name), names.TRIAGE_STATUS) == "Pending"
    ):
        frappe.throw(
            _("AI triage is still running on this ticket. Please wait a moment before applying a macro."),
            frappe.ValidationError,
        )
