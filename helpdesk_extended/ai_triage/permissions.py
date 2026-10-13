"""HDX Ticket Triage: agents only, and a row is readable or writable when its ticket is."""

import frappe

from helpdesk_extended.common.permissions import is_agent


def has_permission(doc, ptype=None, user=None, **kwargs):
	user = user or frappe.session.user
	if not is_agent(user):
		return False
	if not doc.get("ticket") or doc.is_new():
		return True
	ticket_ptype = "read" if ptype in (None, "read", "select", "report", "export", "print") else "write"
	return frappe.has_permission("HD Ticket", ticket_ptype, doc.ticket, user=user)


def permission_query(user=None, doctype=None):
	user = user or frappe.session.user
	return "" if is_agent(user) else "1=0"
