"""Who manages Helpdesk Extended's shared records (views now, macros later), on stock Helpdesk roles."""

import frappe
from pypika.queries import QueryBuilder

MANAGER_ROLES = frozenset({"System Manager", "Agent Manager"})


def is_manager(user: str | None = None) -> bool:
    """Managers see and manage every view and macro: the Administrator user, System and Agent Managers."""
    user = user or frappe.session.user
    return user == "Administrator" or bool(MANAGER_ROLES & set(frappe.get_roles(user)))


def is_agent(user: str | None = None) -> bool:
    """Stock's agent test, for any user (helpdesk.utils.is_agent checks admin rights on the session user)."""
    user = user or frappe.session.user
    return is_manager(user) or "Agent" in frappe.get_roles(user) or bool(frappe.db.exists("HD Agent", {"name": user}))


def team_member_subquery(user: str) -> QueryBuilder:
    """Names of the enabled HD Teams `user` belongs to, as a subquery (stock's membership rule)."""
    Team = frappe.qb.DocType("HD Team")
    TeamMember = frappe.qb.DocType("HD Team Member")
    return (
        frappe.qb.from_(TeamMember)
        .join(Team)
        .on(Team.name == TeamMember.parent)
        .select(TeamMember.parent)
        .where(TeamMember.user == user)
        .where(Team.disabled == 0)
    )


def user_teams(user: str) -> set[str]:
    return {row[0] for row in team_member_subquery(user).run()}
