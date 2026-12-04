"""Customers and guests never see the AI triage fields.

The fields sit at Helpdesk's agent-only permission level (see install.py), so Frappe already leaves them out of
every read that applies permissions: the form, lists, reports, filters and Helpdesk's customer portal. Two places
return a ticket without that check and are handled here:

- The ticket a save returns, from `frappe.client.set_value`, `save` or `PUT /api/resource`. The customer portal
  saves this way. After the save, the document drops the fields the user may not read.
- The ticket's version history, which the desk form loads for anyone who can read the ticket. AI field changes
  are not recorded in it.

Field masking is not used because Frappe also masks `frappe.db.get_value` for the session user, and the triage
job runs as whoever created the ticket, usually the customer.
"""

import frappe
from frappe.model.document import Document

from frappe_helpdesk_essentials.common import names

TRIAGE_FIELDS = frozenset(names.TRIAGE_TICKET_FIELDS.values())


def ticket_on_change(doc: Document, method: str | None = None) -> None:
    """Drop the fields the user may not read from the saved ticket the response returns.

    on_change is the last step of a save, after rules ran in on_update. A later save in the same request restores
    the fields from the database, because Frappe resets fields a user may not write.
    """
    doc.apply_fieldlevel_read_permissions()


def version_before_insert(doc: Document, method: str | None = None) -> None:
    """Leave AI field changes out of an HD Ticket version."""
    if doc.ref_doctype != "HD Ticket" or not doc.data:
        return
    data = frappe.parse_json(doc.data)
    changed = data.get("changed") or []
    kept = [change for change in changed if change[0] not in TRIAGE_FIELDS]
    if len(kept) != len(changed):
        data["changed"] = kept
        doc.data = frappe.as_json(data)
