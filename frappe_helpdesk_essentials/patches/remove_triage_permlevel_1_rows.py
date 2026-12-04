"""Remove the level-1 HD Ticket permission rows an earlier install of the app added for the AI triage fields.

The fields sit at Helpdesk's agent-only permission level, which Helpdesk grants itself; no field uses level 1.
"""

import frappe

TRIAGE_ROLES = ("System Manager", "Agent Manager", "Agent")


def execute() -> None:
    frappe.db.delete("Custom DocPerm", {"parent": "HD Ticket", "permlevel": 1, "role": ["in", TRIAGE_ROLES]})
    frappe.clear_cache(doctype="HD Ticket")
