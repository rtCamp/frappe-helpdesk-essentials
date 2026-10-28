"""Agent, manager and team membership checks for views and macros, based on stock Helpdesk roles."""

import frappe
from pypika.queries import QueryBuilder

MANAGER_ROLES = frozenset({"System Manager", "Agent Manager"})


def is_manager(user: str | None = None) -> bool:
    """Administrator, System Managers and Agent Managers, who see and manage every view and macro."""
    user = user or frappe.session.user
    return user == "Administrator" or bool(MANAGER_ROLES & set(frappe.get_roles(user)))


def is_agent(user: str | None = None) -> bool:
    """Stock Helpdesk's agent check for any user; helpdesk.utils.is_agent only checks the session user."""
    user = user or frappe.session.user
    return is_manager(user) or "Agent" in frappe.get_roles(user) or bool(frappe.db.exists("HD Agent", {"name": user}))


def team_member_subquery(user: str) -> QueryBuilder:
    """Subquery of the enabled HD Teams `user` belongs to, using stock Helpdesk's membership rule."""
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


# Permission types that only read a record; a hook that grants read grants these too.
READ_PTYPES = (None, "read", "select", "report", "export", "print")
