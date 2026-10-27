"""Entry points for running rules from other modules without importing the rules package at module load.

A ticket's "created" trigger pass can be held back through `hdx_defer_created_pass`, for example until its AI
triage settles. `hdx_created_pass_pending` on HD Ticket records that the pass is owed.
"""

import frappe
from frappe.model.document import Document
from frappe.utils import cint

from frappe_helpdesk_extended.common import names


def is_created_pass_pending(ticket_name: str | int) -> bool:
    """True when a held "created" pass is still owed to this ticket."""
    return bool(frappe.db.get_value("HD Ticket", str(ticket_name), names.CREATED_PASS_PENDING))


def claim_created_pass(ticket_name: str | int) -> bool:
    """Atomically take ownership of the owed "created" pass.

    A single conditional UPDATE instead of read-then-clear, so two workers racing on the same ticket cannot both
    run it. The pass sends autoreplies and assigns agents, so it must run exactly once.
    """
    ticket = frappe.qb.DocType("HD Ticket")
    field = getattr(ticket, names.CREATED_PASS_PENDING)
    frappe.qb.update(ticket).set(field, 0).where((ticket.name == str(ticket_name)) & (field == 1)).run()
    return cint(frappe.db._cursor.rowcount) == 1


def run_deferred_created_pass(ticket_name: str | int, *, fire: bool = True) -> bool:
    """Claim the owed "created" pass and run it unless `fire` is False.

    Returns False when nothing was owed or another worker already claimed it.
    """
    from frappe_helpdesk_extended.rules.triggers import run_deferred_created_pass as run

    return run(ticket_name, fire=fire)


def run_updated_pass(ticket_name: str | int, before_doc: Document | None = None) -> None:
    """Run the "updated" trigger pass on a ticket written without a save, such as by the triage job.

    `before_doc` is the ticket as it was before that write, so "changed" conditions see the change. Without it
    the ticket is compared with itself. Skipped while the ticket is being inserted in this request, since its
    "created" pass covers that.
    """
    from frappe_helpdesk_extended.rules.triggers import process_triggers

    if str(ticket_name) in (getattr(frappe.local, "hdx_inserted_tickets", None) or ()):
        return
    process_triggers(frappe.get_doc("HD Ticket", str(ticket_name)), event="updated", before_doc=before_doc)
