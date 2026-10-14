"""HD View permissions: who sees and who manages a view.

A view's scope is Global (`public`), Team (`hdx_team_restricted` with rows in `hdx_teams`) or Personal
(owned through `user`). Managers (common.permissions.is_manager) see and manage every view. Other agents
read Global views, Team views of a team they belong to and their own Personal views, and may create, edit
and delete only their own Personal views. Customers and customer-portal views keep stock Helpdesk's rules.
"""

from typing import Any

import frappe
from frappe import _
from frappe.model.document import Document

from frappe_helpdesk_extended.common import names
from frappe_helpdesk_extended.common.permissions import is_agent, is_manager, user_teams

GLOBAL, TEAM, PERSONAL = "Global", "Team", "Personal"


def scope(doc: Document) -> str:
    if doc.get("public"):
        return GLOBAL
    if doc.get(names.VIEW_TEAM_RESTRICTED):
        return TEAM
    return PERSONAL


def doc_teams(doc: Document) -> set[str]:
    return {row.team for row in doc.get(names.VIEW_TEAMS) or [] if row.team}


def _stock_rules_apply(doc: Document, user: str) -> bool:
    return bool(doc.get("is_customer_portal")) or not is_agent(user)


def can_read(doc: Document, user: str) -> bool:
    view_scope = scope(doc)
    if view_scope == GLOBAL:
        return True
    if view_scope == TEAM:
        return bool(doc_teams(doc) & user_teams(user))
    return doc.get("user") == user


def has_permission(doc: Document, ptype: str | None = None, user: str | None = None, **kwargs: Any) -> bool:
    user = user or frappe.session.user
    if _stock_rules_apply(doc, user) or is_manager(user):
        return True
    if ptype == "read":
        return can_read(doc, user)
    return scope(doc) == PERSONAL and doc.get("user") in (user, None, "")


def permission_query(user: str | None = None, doctype: str | None = None) -> str:
    user = user or frappe.session.user
    if not is_agent(user) or is_manager(user):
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
    """HD View validate: a team view names its teams, and only managers give a view a shared scope."""
    if doc.get(names.VIEW_TEAM_RESTRICTED):
        if doc.get("public"):
            frappe.throw(_("A view is either public or restricted to teams, not both."))
        if not doc_teams(doc):
            frappe.throw(_("Pick at least one team for a team-restricted view."))

    user = frappe.session.user
    if _stock_rules_apply(doc, user) or is_manager(user) or scope(doc) == PERSONAL:
        return
    before = None if doc.is_new() else doc.get_doc_before_save()
    if before and scope(before) == scope(doc) and doc_teams(before) == doc_teams(doc):
        return
    frappe.throw(
        _("Only Agent Managers can make a view {0}.").format(
            _("public") if scope(doc) == GLOBAL else _("team-restricted")
        ),
        frappe.PermissionError,
    )
