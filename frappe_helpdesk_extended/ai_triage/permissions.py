"""HDX Triage Log: agents only, and a row is readable or writable when its ticket is."""

from typing import Any

import frappe
from frappe.model.db_query import DatabaseQuery
from frappe.model.document import Document

from frappe_helpdesk_extended.common.permissions import is_agent


def has_permission(doc: Document, ptype: str | None = None, user: str | None = None, **kwargs: Any) -> bool:
    user = user or frappe.session.user
    if not is_agent(user):
        return False
    if not doc.get("ticket") or doc.is_new():
        return True
    ticket_ptype = "read" if ptype in (None, "read", "select", "report", "export", "print") else "write"
    return frappe.has_permission("HD Ticket", ticket_ptype, doc.ticket, user=user)


def permission_query(user: str | None = None, doctype: str | None = None) -> str:
    """Agents list the logs of the tickets they may list, under the same conditions the apps set for HD Ticket
    (such as stock Helpdesk's restriction to the agent's teams)."""
    user = user or frappe.session.user
    if not is_agent(user):
        return "1=0"
    where = DatabaseQuery("HD Ticket", user=user).get_permission_query_conditions()
    if not where:
        return ""
    return f"`tabHDX Triage Log`.ticket in (select `tabHD Ticket`.name from `tabHD Ticket` where {where})"
