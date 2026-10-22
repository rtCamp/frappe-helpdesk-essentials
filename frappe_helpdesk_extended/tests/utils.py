"""Shared test helpers: tickets, rules, users, and resetting the request-scoped rule state."""

import json

import frappe
from frappe.tests import IntegrationTestCase

from frappe_helpdesk_extended.common import names

PREFIX = "_hdx_test_"
REQUESTER = "hdx.requester@example.com"

REQUEST_STATE = (
    "hdx_triage_inserting",
    "hdx_triage_inbound",
    "hdx_trigger_list",
    "hdx_processed_triggers",
    "hdx_rules_processing",
    "hdx_inserted_tickets",
    "hdx_rule_communications",
    "hdx_rule_registry",
    "hdx_trigger_batches",
)


def reset_rule_state() -> None:
    """Forget what this "request" already ran, as a new request would."""
    for name in REQUEST_STATE:
        setattr(frappe.local, name, None)
    frappe.flags.hdx_in_rules = False


class RulesTestCase(IntegrationTestCase):
    """Each test runs as Administrator inside its own savepoint, with fresh rule state and only its own rules.

    Rules already on the site (e.g. migrated ones) are switched off for the test and back on by the rollback.
    """

    def setUp(self):
        frappe.set_user("Administrator")
        frappe.db.savepoint("hdx_rules_test")
        for doctype in (names.TRIGGER, names.AUTOMATION):
            frappe.db.set_value(doctype, {"disabled": 0}, "disabled", 1, update_modified=False)
        reset_rule_state()

    def tearDown(self):
        frappe.set_user("Administrator")
        frappe.db.rollback(save_point="hdx_rules_test")
        reset_rule_state()


def make_ticket(subject="ticket", **fields):
    doc = {
        "doctype": "HD Ticket",
        "subject": f"{PREFIX}{subject}",
        "raised_by": REQUESTER,
        "description": "test",
    }
    doc.update(fields)
    ticket = frappe.get_doc(doc).insert(ignore_permissions=True)
    reset_rule_state()  # the insert ran in this "request"; tests act as the next one
    return ticket


def make_category(label="category"):
    return frappe.get_doc({"doctype": names.TRIGGER_CATEGORY, "category_name": f"{PREFIX}{label}"}).insert(
        ignore_permissions=True
    )


def action(category, sub_category, value=None, subject=None, message=None):
    return {
        "category": category,
        "sub_category": sub_category,
        "value": value,
        "subject": subject,
        "message": message,
    }


def make_trigger(meet_all=None, meet_any=None, actions=(), category=None, label="trigger", **fields):
    category = category or make_category(label)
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
    ).insert(ignore_permissions=True)
    reset_rule_state()
    return trigger


def make_automation(meet_all=None, meet_any=None, actions=(), label="automation"):
    return frappe.get_doc(
        {
            "doctype": names.AUTOMATION,
            "automation_name": f"{PREFIX}{label}",
            "meet_all": json.dumps(meet_all or []),
            "meet_any": json.dumps(meet_any or []),
            "actions": list(actions),
        }
    ).insert(ignore_permissions=True)


def make_agent(email, roles=("Agent",)):
    if not frappe.db.exists("User", email):
        frappe.get_doc(
            {"doctype": "User", "email": email, "first_name": email.split("@")[0], "send_welcome_email": 0}
        ).insert(ignore_permissions=True)
    frappe.get_doc("User", email).add_roles(*roles)
    if not frappe.db.exists("HD Agent", email):
        frappe.get_doc({"doctype": "HD Agent", "user": email, "agent_name": email, "is_active": 1}).insert(
            ignore_permissions=True
        )
    return email


def receive_email(ticket, content="<p>reply</p>", sender=REQUESTER, sent_or_received="Received"):
    """Insert a Communication on the ticket the way inbound mail does."""
    reset_rule_state()
    comm = frappe.get_doc(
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
    comm.flags.in_receive = True
    return comm.insert(ignore_permissions=True)


def tags(ticket_name) -> set[str]:
    raw = frappe.db.get_value("HD Ticket", ticket_name, "_user_tags") or ""
    return {t for t in raw.split(",") if t}


def assignees(ticket_name) -> list[str]:
    raw = frappe.db.get_value("HD Ticket", ticket_name, "_assign")
    return json.loads(raw) if raw else []
