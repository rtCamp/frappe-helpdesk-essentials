"""Shared test helpers: tickets, rules, macros, users, and resetting the request-scoped rule state."""

import json
from contextlib import contextmanager
from unittest.mock import patch

import frappe
from frappe.tests import IntegrationTestCase

from frappe_helpdesk_essentials.common import names
from frappe_helpdesk_essentials.rules.triggers import reset_transaction_state

PREFIX = "_hdx_test_"
REQUESTER = "hdx.requester@example.com"

# Request-scoped state outside the trigger run's transaction state (rules.triggers.TRANSACTION_STATE).
REQUEST_STATE = ("hdx_triage_inserting", "hdx_triage_inbound", "hdx_rules_processing", "hdx_trigger_batches")


def reset_rule_state() -> None:
    """Forget what the current request already ran, as a new request would."""
    reset_transaction_state()
    for name in REQUEST_STATE:
        setattr(frappe.local, name, None)
    frappe.flags.hdx_in_rules = False


class RulesTestCase(IntegrationTestCase):
    """Runs each test as Administrator in its own savepoint, with fresh rule state and only its own rules."""

    def setUp(self):
        frappe.set_user("Administrator")
        frappe.db.savepoint("hdx_rules_test")
        # Rules already on the site are disabled here and re-enabled by the rollback.
        for doctype in (names.TRIGGER, names.AUTOMATION):
            frappe.db.set_value(doctype, {"disabled": 0}, "disabled", 1, update_modified=False)
        reset_rule_state()

    def tearDown(self):
        frappe.set_user("Administrator")
        frappe.db.rollback(save_point="hdx_rules_test")
        reset_rule_state()


@contextmanager
def as_user(user):
    frappe.set_user(user)
    try:
        yield
    finally:
        frappe.set_user("Administrator")


def patch_hooks(**overrides):
    """Patch frappe.get_hooks so the named hooks return the given values and all others stay real."""
    real_get_hooks = frappe.get_hooks

    def get_hooks(hook=None, *args, **kwargs):
        if hook in overrides:
            return overrides[hook]
        return real_get_hooks(hook, *args, **kwargs)

    return patch("frappe.get_hooks", side_effect=get_hooks)


def make_ticket(subject="ticket", **fields):
    ticket = frappe.get_doc(
        {
            "doctype": "HD Ticket",
            "subject": f"{PREFIX}{subject}",
            "raised_by": REQUESTER,
            "description": "test",
            **fields,
        }
    ).insert(ignore_permissions=True)
    # The insert ran its own rules; the test acts as the next request.
    reset_rule_state()
    return ticket


def action(category, sub_category, value=None, subject=None, message=None):
    return {
        "category": category,
        "sub_category": sub_category,
        "value": value,
        "subject": subject,
        "message": message,
    }


def add_tag(tag):
    return action("Ticket", "_add_tags", tag)


def make_trigger(
    meet_all=None, meet_any=None, actions=(), category=None, label="trigger", skip_validation=False, **fields
):
    category = category or frappe.get_doc(
        {"doctype": names.TRIGGER_CATEGORY, "category_name": f"{PREFIX}{label}"}
    ).insert(ignore_permissions=True)
    trigger = frappe.get_doc(
        {
            "doctype": names.TRIGGER,
            "trigger_name": f"{PREFIX}{label}",
            "trigger_category": category.name,
            "meet_all": json.dumps(meet_all or []),
            "meet_any": json.dumps(meet_any or []),
            "actions": list(actions),
            **fields,
        }
    )
    # Skips save-time validation, so a test can reach the run-time guards.
    trigger.flags.ignore_validate = skip_validation
    trigger.insert(ignore_permissions=True)
    reset_rule_state()
    return trigger


def make_automation(meet_all=None, meet_any=None, actions=(), label="automation", skip_validation=False):
    automation = frappe.get_doc(
        {
            "doctype": names.AUTOMATION,
            "automation_name": f"{PREFIX}{label}",
            "meet_all": json.dumps(meet_all or []),
            "meet_any": json.dumps(meet_any or []),
            "actions": list(actions),
        }
    )
    automation.flags.ignore_validate = skip_validation
    return automation.insert(ignore_permissions=True)


def macro_action(field, value):
    return {"field": field, "value": value}


def make_macro(actions=(), label="macro", scope="Global", teams=(), **fields):
    return frappe.get_doc(
        {
            "doctype": names.MACRO,
            "title": f"{PREFIX}{label}",
            "available_for": scope,
            "teams": [{"team": team} for team in teams],
            "enabled": 1,
            "actions": list(actions),
            **fields,
        }
    ).insert()


def make_user(email, roles, user_type="System User"):
    if not frappe.db.exists("User", email):
        frappe.get_doc(
            {
                "doctype": "User",
                "email": email,
                "first_name": email.split("@")[0],
                "send_welcome_email": 0,
                "user_type": user_type,
            }
        ).insert(ignore_permissions=True)
    user = frappe.get_doc("User", email)
    user.add_roles(*[role for role in roles if role not in frappe.get_roles(email)])
    return user


def make_agent(email, roles=("Agent",)):
    make_user(email, roles)
    if not frappe.db.exists("HD Agent", email):
        frappe.get_doc({"doctype": "HD Agent", "user": email, "agent_name": email, "is_active": 1}).insert(
            ignore_permissions=True
        )
    return email


def make_team(team_name, members):
    if frappe.db.exists("HD Team", team_name):
        frappe.delete_doc("HD Team", team_name, force=True, ignore_permissions=True)
    return frappe.get_doc(
        {"doctype": "HD Team", "team_name": team_name, "users": [{"user": member} for member in members]}
    ).insert(ignore_permissions=True)


def receive_email(ticket, content="<p>reply</p>", sender=REQUESTER, sent_or_received="Received"):
    """Insert a Communication on the ticket the way inbound mail does."""
    reset_rule_state()
    communication = frappe.get_doc(
        {
            "doctype": "Communication",
            "communication_type": "Communication",
            "communication_medium": "Email",
            "sent_or_received": sent_or_received,
            "subject": f"Re: {ticket.subject}",
            "content": content,
            "sender": sender,
            "reference_doctype": "HD Ticket",
            "reference_name": ticket.name,
        }
    )
    communication.flags.in_receive = True
    return communication.insert(ignore_permissions=True)


def tags(ticket_name) -> set[str]:
    raw = frappe.db.get_value("HD Ticket", ticket_name, "_user_tags") or ""
    return {tag for tag in raw.split(",") if tag}


def assignees(ticket_name) -> list[str]:
    raw = frappe.db.get_value("HD Ticket", ticket_name, "_assign")
    return json.loads(raw) if raw else []


def note_filters(ticket_name, **fields) -> dict:
    """Filters for a ticket's internal notes (core Comments), plus any extra field filters."""
    return {"reference_doctype": names.TICKET, "comment_type": names.NOTE_TYPE, "reference_name": ticket_name, **fields}
