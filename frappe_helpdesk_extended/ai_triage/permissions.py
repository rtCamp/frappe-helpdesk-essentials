"""HDX Ticket Triage: agents only, and a row is readable or writable when its ticket is."""

from typing import Any

import frappe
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
    user = user or frappe.session.user
    return "" if is_agent(user) else "1=0"
