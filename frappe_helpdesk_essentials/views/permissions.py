"""HD View permissions: who sees and who manages a view.

A view's scope is Public (`public`), Team (`hdx_team_restricted` with rows in `hdx_teams`) or Private (owned
through `user`). Managers see and manage every view. Other agents read Public views, Team views of a team they
belong to and their own Private views, and may create, edit and delete only their own Private views. Customers
and customer-portal views keep stock Helpdesk's rules.
"""

from typing import Any

import frappe
from frappe import _
from frappe.model.document import Document
from helpdesk.utils import is_agent_manager

from frappe_helpdesk_essentials.common import names
from frappe_helpdesk_essentials.common.permissions import READ_PTYPES, is_agent, user_teams

PUBLIC, TEAM, PRIVATE = "Public", "Team", "Private"


def scope(doc: Document) -> str:
    if doc.get("public"):
        return PUBLIC
    if doc.get(names.VIEW_TEAM_RESTRICTED):
        return TEAM
    return PRIVATE


def doc_teams(doc: Document) -> set[str]:
    return {row.team for row in doc.get(names.VIEW_TEAMS) or [] if row.team}


def _stock_rules_apply(doc: Document, user: str) -> bool:
    return bool(doc.get("is_customer_portal")) or not is_agent(user)


def can_read(doc: Document, user: str) -> bool:
    view_scope = scope(doc)
    if view_scope == PUBLIC:
        return True
    if view_scope == TEAM:
        return bool(doc_teams(doc) & user_teams(user))
    return doc.get("user") == user


def has_permission(doc: Document, ptype: str | None = None, user: str | None = None, **kwargs: Any) -> bool:
    """Judged on the view as saved: a write that also changes the view's scope, owner or portal flag must not
    grant itself access."""
    user = user or frappe.session.user
    if is_agent_manager(user):
        return True
    stored = doc if ptype in READ_PTYPES else _stored(doc)
    if _stock_rules_apply(stored, user):
        return True
    if ptype in READ_PTYPES:
        return can_read(stored, user)
    return scope(stored) == PRIVATE and stored.get("user") in (user, None, "")


def _stored(doc: Document) -> Document:
    if doc.is_new() or not doc.name or not frappe.db.exists("HD View", doc.name):
        return doc
    return frappe.get_doc("HD View", doc.name)


def permission_query(user: str | None = None, doctype: str | None = None) -> str:
    user = user or frappe.session.user
    if not is_agent(user) or is_agent_manager(user):
        return ""

    user_escaped = frappe.db.escape(user)
    return (
        "(`tabHD View`.is_customer_portal = 1"
        f" or `tabHD View`.user = {user_escaped}"
        " or `tabHD View`.public = 1"
        f" or (`tabHD View`.{names.VIEW_TEAM_RESTRICTED} = 1 and exists ("
        f"select 1 from `tab{names.VIEW_TEAM}` vt"
        " join `tabHD Team Member` tm on tm.parent = vt.team"
        " join `tabHD Team` t on t.name = vt.team and t.disabled = 0"
        f" where vt.parent = `tabHD View`.name and vt.parentfield = '{names.VIEW_TEAMS}'"
        f" and tm.user = {user_escaped})))"
    )


def validate(doc: Document, method: str | None = None) -> None:
    """A team view must name its teams, and only managers may give a view a shared scope."""
    if doc.get(names.VIEW_TEAM_RESTRICTED):
        if doc.get("public"):
            frappe.throw(_("A view is either public or for teams, not both."))
        if not doc_teams(doc):
            frappe.throw(_("At least one team is required for a team view."))

    user = frappe.session.user
    if is_agent_manager(user):
        return
    before = None if doc.is_new() else doc.get_doc_before_save()
    if before and not _stock_rules_apply(before, user) and doc.get("is_customer_portal"):
        frappe.throw(_("Only Agent Managers can move a view to the customer portal."), frappe.PermissionError)
    if _stock_rules_apply(doc, user):
        return
    if scope(doc) == PRIVATE:
        if doc.get("user") not in (user, None, ""):
            frappe.throw(_("A private view belongs to the agent who creates it."), frappe.PermissionError)
        if before and (scope(before) != PRIVATE or before.get("user") not in (user, None, "")):
            frappe.throw(_("Only Agent Managers can take over a view."), frappe.PermissionError)
        return
    if before and scope(before) == scope(doc) and doc_teams(before) == doc_teams(doc):
        return
    if scope(doc) == PUBLIC:
        frappe.throw(_("Only Agent Managers can make a view public."), frappe.PermissionError)
    frappe.throw(_("Only Agent Managers can share a view with teams."), frappe.PermissionError)
