"""Agent and team membership checks for views, macros and triage logs, based on stock Helpdesk's."""

import frappe
from helpdesk.utils import get_agents_team, is_agent_manager
from helpdesk.utils import is_agent as is_helpdesk_agent


def is_agent(user: str | None = None) -> bool:
    """Helpdesk's agent check, which also counts managers (System Managers) without the Agent role."""
    user = user or frappe.session.user
    return is_helpdesk_agent(user) or is_agent_manager(user)


def user_teams(user: str) -> set[str]:
    """The enabled HD Teams `user` belongs to."""
    return {team.team_name for team in get_agents_team(user)}


# Permission types that only read a record; a hook that grants read grants these too.
READ_PTYPES = (None, "read", "select", "report", "export", "print")
