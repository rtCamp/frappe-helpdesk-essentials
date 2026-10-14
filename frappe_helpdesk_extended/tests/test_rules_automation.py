"""Automations: candidate selection in SQL, the in-memory checks, and the settings switch."""

from unittest.mock import patch

import frappe
from frappe.desk.form.assign_to import add as assign
from frappe.query_builder import DocType
from frappe.utils import add_to_date, now_datetime

from frappe_helpdesk_extended.common import names
from frappe_helpdesk_extended.rules import automation
from frappe_helpdesk_extended.rules.automation import _build_condition

from .utils import RulesTestCase, action, make_agent, make_automation, make_ticket, tags

AGENT = "hdx.auto.agent@example.com"


def tag(name):
    return action("Ticket", "_add_tags", name)


def hours_ago(hours):
    return add_to_date(now_datetime(), hours=-hours)


class TestAutomations(RulesTestCase):
    def setUp(self):
        super().setUp()
        # The runner commits per batch, which would end the test's savepoint and keep its rows.
        commit = patch("frappe.db.commit")
        commit.start()
        self.addCleanup(commit.stop)
        frappe.db.set_single_value(names.SETTINGS, "automations_enabled", 1)

    def test_hours_since_status(self):
        stale, fresh = make_ticket("stale"), make_ticket("fresh")
        frappe.db.set_value("HD Ticket", stale.name, names.STATUS_CHANGED_ON, hours_ago(50))
        frappe.db.set_value("HD Ticket", fresh.name, names.STATUS_CHANGED_ON, hours_ago(1))
        make_automation([["Ticket", "_hours_since_status_Open", ">", "48"]], actions=[tag("stale")])
        automation.execute()
        self.assertIn("stale", tags(stale.name))
        self.assertNotIn("stale", tags(fresh.name))

    def test_assignee_condition_goes_through_todo(self):
        make_agent(AGENT)
        mine, other = make_ticket("mine"), make_ticket("other")
        assign({"doctype": "HD Ticket", "name": mine.name, "assign_to": [AGENT]})
        make_automation([["Ticket", "_assignee", "==", AGENT]], actions=[tag("mine")])
        automation.execute()
        self.assertIn("mine", tags(mine.name))
        self.assertNotIn("mine", tags(other.name))

    def test_assignee_sentinel_is_checked_per_ticket(self):
        ticket = make_ticket()
        criterion = _build_condition(["Ticket", "_assignee", "==", "(requester)"], DocType("HD Ticket"))
        self.assertIsNone(criterion)
        make_automation([["Ticket", "_assignee", "!=", "(requester)"]], actions=[tag("not-requester")])
        automation.execute()
        self.assertIn("not-requester", tags(ticket.name))

    def test_actions_and_assignment(self):
        make_agent(AGENT)
        ticket = make_ticket(priority="Low")
        make_automation(
            [["Ticket", "priority", "==", "Low"]],
            actions=[action("Ticket", "priority", "High"), action("Ticket", "_assignee", AGENT)],
        )
        automation.execute()
        row = frappe.db.get_value("HD Ticket", ticket.name, ["priority", "_assign"], as_dict=True)
        self.assertEqual(row.priority, "High")
        self.assertIn(AGENT, row._assign)

    def test_meet_any_mixing_sql_and_memory(self):
        ticket = make_ticket(priority="Low")
        frappe.db.set_value("HD Ticket", ticket.name, "_user_tags", "vip")
        make_automation(
            meet_any=[["Ticket", "priority", "==", "Urgent"], ["Ticket", "_tags", "in", "vip"]],
            actions=[tag("matched")],
        )
        automation.execute()
        self.assertIn("matched", tags(ticket.name))

    def test_closed_and_held_tickets_are_skipped(self):
        closed, held = make_ticket("closed"), make_ticket("held")
        frappe.db.set_value("HD Ticket", closed.name, "status", "Closed")
        frappe.db.set_value("HD Ticket", held.name, names.CREATED_PASS_PENDING, 1)
        make_automation([["Ticket", "_hours_since_created", ">=", "0"]], actions=[tag("ran")])
        automation.execute()
        self.assertNotIn("ran", tags(closed.name))
        self.assertNotIn("ran", tags(held.name))

    def test_switched_off_in_settings(self):
        ticket = make_ticket()
        frappe.db.set_single_value(names.SETTINGS, "automations_enabled", 0)
        make_automation([["Ticket", "_hours_since_created", ">=", "0"]], actions=[tag("ran")])
        automation.execute()
        self.assertNotIn("ran", tags(ticket.name))

    def test_registered_category_without_sql_is_checked_per_ticket(self):
        ticket = make_ticket()
        entry = {
            "category": "Probe",
            "evaluate": "frappe_helpdesk_extended.tests.test_rules_automation.probe_evaluate",
        }
        with patch("frappe_helpdesk_extended.common.registry.rule_condition", return_value=entry):
            make_automation([["Probe", "ticket", "==", ticket.name]], actions=[tag("probe")])
            automation.execute()
        self.assertIn("probe", tags(ticket.name))

    def test_commits_per_batch_without_losing_tickets(self):
        made = [make_ticket(f"batch{i}") for i in range(3)]
        make_automation([["Ticket", "_hours_since_created", ">=", "0"]], actions=[tag("ran")])
        with patch.object(automation, "BATCH_SIZE", 2), patch("frappe.db.commit") as commit:
            automation.execute()
        self.assertGreaterEqual(commit.call_count, 2)
        self.assertTrue(all("ran" in tags(t.name) for t in made))


def probe_evaluate(ticket, field, operator, expected, ctx):
    return str(ticket.name) == str(expected)
