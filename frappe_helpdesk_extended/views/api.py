"""The settings list of all agent views."""

import frappe
from frappe import _
from frappe.query_builder import DocType

from frappe_helpdesk_extended.common import names
from frappe_helpdesk_extended.common.permissions import is_manager


def _attach_team_rows(views: list[dict]) -> None:
    """Add each view's teams as `hdx_teams: [{"team": ...}]`, the shape frappe.client.get returns."""
    for view in views:
        view[names.VIEW_TEAMS] = []
    restricted = [view["name"] for view in views if view.get(names.VIEW_TEAM_RESTRICTED)]
    if not restricted:
        return

    ViewTeam = DocType(names.VIEW_TEAM)
    rows = (
        frappe.qb.from_(ViewTeam)
        .select(ViewTeam.parent, ViewTeam.team)
        .where(ViewTeam.parentfield == names.VIEW_TEAMS)
        .where(ViewTeam.parent.isin(restricted))
        .orderby(ViewTeam.idx)
        .run(as_dict=True)
    )
    by_parent: dict[str, list[dict]] = {}
    for row in rows:
        by_parent.setdefault(row.parent, []).append({"team": row.team})
    for view in views:
        view[names.VIEW_TEAMS] = by_parent.get(view["name"], [])


@frappe.whitelist(methods=["GET"])
@frappe.read_only()
def get_all_views(dt: str | None = None) -> list[dict]:
    """Every agent view with its teams, disabled ones included, for the settings page. Managers only."""
    if not is_manager():
        frappe.throw(_("Only Agent Managers can manage views."), frappe.PermissionError)

    HDView = DocType("HD View")
    query = (
        frappe.qb.from_(HDView)
        .select(
            HDView.name,
            HDView.label,
            HDView.icon,
            HDView.public,
            HDView.pinned,
            HDView.is_default,
            HDView.is_standard,
            HDView[names.VIEW_TEAM_RESTRICTED],
            HDView[names.VIEW_DISABLED],
            HDView.user,
            HDView.dt,
            HDView.is_customer_portal,
        )
        .where(HDView.is_customer_portal == 0)
        .orderby(HDView.is_default, order=frappe.qb.desc)
        .orderby(HDView.label, order=frappe.qb.asc)
    )
    if dt:
        query = query.where(HDView.dt == dt)
    views = query.run(as_dict=True)
    _attach_team_rows(views)
    return views
