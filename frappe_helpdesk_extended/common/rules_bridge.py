"""What other parts of the app call to run rules, without importing the rules package themselves.

A ticket's "created" trigger pass can be held back (`hdx_defer_created_pass`, e.g. until its AI triage
settles); `hdx_created_pass_pending` on HD Ticket records that it is owed.
"""

import frappe
from frappe.utils import cint

from frappe_helpdesk_extended.common import names


def is_created_pass_pending(ticket_name: str | int) -> bool:
    """True when a held ``created`` pass is still owed to this ticket."""
    return bool(frappe.db.get_value("HD Ticket", str(ticket_name), names.CREATED_PASS_PENDING))


def claim_created_pass(ticket_name: str | int) -> bool:
    """Atomically take ownership of the owed ``created`` pass.

    A single conditional UPDATE, not read-then-clear, so two workers racing on the same ticket can't both
    fire it — it sends autoreplies and assigns agents, so exactly-once matters.
    """
    ticket = frappe.qb.DocType("HD Ticket")
    field = getattr(ticket, names.CREATED_PASS_PENDING)
    frappe.qb.update(ticket).set(field, 0).where((ticket.name == str(ticket_name)) & (field == 1)).run()
    return cint(frappe.db._cursor.rowcount) == 1


def run_deferred_created_pass(ticket_name: str | int, *, fire: bool = True) -> bool:
    """Release the owed ``created`` pass: claim it, and run it unless ``fire`` is False.

    Returns False when nothing was owed or another worker already claimed it.
    """
    from frappe_helpdesk_extended.rules.triggers import run_deferred_created_pass as run

    return run(ticket_name, fire=fire)


def run_updated_pass(ticket_name: str | int) -> None:
    """Run the ``updated`` trigger pass on a ticket whose related data changed (e.g. its triage row).

    Not while the ticket is being inserted in this request: its "created" pass covers that.
    """
    from frappe_helpdesk_extended.rules.triggers import process_triggers

    if str(ticket_name) in (getattr(frappe.local, "hdx_inserted_tickets", None) or ()):
        return
    process_triggers(frappe.get_doc("HD Ticket", str(ticket_name)), event="updated")
