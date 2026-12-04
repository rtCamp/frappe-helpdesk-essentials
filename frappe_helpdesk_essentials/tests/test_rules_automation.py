"""Automations: candidate selection in SQL, the in-memory checks, and the settings switch."""

from unittest.mock import patch

import frappe
from frappe.desk.form.assign_to import add as assign
from frappe.query_builder import DocType
from frappe.utils import add_to_date, now_datetime

from frappe_helpdesk_essentials.common import names
from frappe_helpdesk_essentials.rules import automation
from frappe_helpdesk_essentials.rules.automation import _build_condition

from .utils import (
    RulesTestCase,
    action,
    add_tag,
    as_user,
    assignees,
    make_agent,
    make_automation,
    make_ticket,
    note_filters,
    tags,
)

AGENT = "hdx.auto.agent@example.com"
EVERY_TICKET = [["Ticket", "_hours_since_created", ">=", "0"]]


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
        make_automation([["Ticket", "_hours_since_status_Open", ">", "48"]], actions=[add_tag("stale")])
        automation.execute()
        self.assertIn("stale", tags(stale.name))
        self.assertNotIn("stale", tags(fresh.name))

    def test_set_tags(self):
        ticket = make_ticket()
        frappe.db.set_value("HD Ticket", ticket.name, "_user_tags", "old,other")
        make_automation(EVERY_TICKET, actions=[action("Ticket", "_set_tags", "triaged,vip")])
        with patch.object(automation, "_candidates", return_value=[ticket.name]):
            automation.execute()
        self.assertEqual(tags(ticket.name), {"triaged", "vip"})

    def test_a_ticket_changed_after_the_candidate_query_is_checked_again(self):
        """The candidate query reads a snapshot; an agent's later change must not be overwritten."""
        ticket = make_ticket()
        make_automation(
            [*EVERY_TICKET, ["Ticket", "status", "==", "Open"]], actions=[action("Ticket", "status", "Resolved")]
        )
        frappe.db.set_value("HD Ticket", ticket.name, "status", "Replied")
        with patch.object(automation, "_candidates", return_value=[ticket.name]):
            automation.execute()
        self.assertEqual(frappe.db.get_value("HD Ticket", ticket.name, "status"), "Replied")

    def test_a_malformed_condition_matches_nothing(self):
        ticket = make_ticket()
        make_automation(
            [*EVERY_TICKET, ["Ticket", "priority", "=="]], actions=[add_tag("malformed")], skip_validation=True
        )
        automation.execute()
        self.assertNotIn("malformed", tags(ticket.name))

    def test_check_field_conditions(self):
        portal, other = make_ticket("portal"), make_ticket("other")
        frappe.db.set_value("HD Ticket", portal.name, "via_customer_portal", 1)
        frappe.db.set_value("HD Ticket", other.name, "via_customer_portal", 0)
        make_automation([*EVERY_TICKET, ["Ticket", "via_customer_portal", "==", "Yes"]], actions=[add_tag("portal")])
        make_automation(
            [*EVERY_TICKET, ["Ticket", "via_customer_portal", "!=", "Yes"]],
            actions=[add_tag("not-portal")],
            label="not",
        )
        automation.execute()
        self.assertIn("portal", tags(portal.name))
        self.assertNotIn("portal", tags(other.name))
        self.assertIn("not-portal", tags(other.name))
        self.assertNotIn("not-portal", tags(portal.name))

    def test_hours_since_a_status_with_a_space_in_its_name(self):
        """The editor writes the status as a slug: "On Hold" becomes On_Hold."""
        if not frappe.db.exists("HD Ticket Status", "On Hold"):
            frappe.get_doc({"doctype": "HD Ticket Status", "label_agent": "On Hold", "category": "Paused"}).insert(
                ignore_permissions=True
            )
        ticket = make_ticket()
        frappe.db.set_value("HD Ticket", ticket.name, {"status": "On Hold", names.STATUS_CHANGED_ON: hours_ago(5)})
        make_automation([["Ticket", "_hours_since_status_On_Hold", ">=", "2"]], actions=[add_tag("held")])
        automation.execute()
        self.assertIn("held", tags(ticket.name))

    def test_assignee_condition_goes_through_todo(self):
        make_agent(AGENT)
        mine, other = make_ticket("mine"), make_ticket("other")
        assign({"doctype": "HD Ticket", "name": mine.name, "assign_to": [AGENT]})
        make_automation([["Ticket", "_assignee", "==", AGENT]], actions=[add_tag("mine")])
        automation.execute()
        self.assertIn("mine", tags(mine.name))
        self.assertNotIn("mine", tags(other.name))

    def test_assignee_sentinel_is_checked_per_ticket(self):
        ticket = make_ticket()
        criterion = _build_condition(["Ticket", "_assignee", "==", "(requester)"], DocType("HD Ticket"))
        self.assertIsNone(criterion)
        make_automation([["Ticket", "_assignee", "!=", "(requester)"]], actions=[add_tag("not-requester")])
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
            actions=[add_tag("matched")],
        )
        automation.execute()
        self.assertIn("matched", tags(ticket.name))

    def test_closed_and_held_tickets_are_skipped(self):
        closed, held = make_ticket("closed"), make_ticket("held")
        frappe.db.set_value("HD Ticket", closed.name, "status", "Closed")
        frappe.db.set_value("HD Ticket", held.name, names.CREATED_PASS_PENDING, 1)
        make_automation(EVERY_TICKET, actions=[add_tag("ran")])
        automation.execute()
        self.assertNotIn("ran", tags(closed.name))
        self.assertNotIn("ran", tags(held.name))

    def test_switched_off_in_settings(self):
        ticket = make_ticket()
        frappe.db.set_single_value(names.SETTINGS, "automations_enabled", 0)
        make_automation(EVERY_TICKET, actions=[add_tag("ran")])
        automation.execute()
        self.assertNotIn("ran", tags(ticket.name))

    def test_commits_per_batch_without_losing_tickets(self):
        tickets = [make_ticket(f"batch{index}") for index in range(3)]
        make_automation(EVERY_TICKET, actions=[add_tag("ran")])
        with patch.object(automation, "BATCH_SIZE", 2), patch("frappe.db.commit") as commit:
            automation.execute()
        self.assertGreaterEqual(commit.call_count, 2)
        self.assertTrue(all("ran" in tags(ticket.name) for ticket in tickets))

    def test_a_failing_ticket_keeps_none_of_its_writes(self):
        ticket = make_ticket(priority="Low")
        make_automation(EVERY_TICKET, actions=[add_tag("ran")])

        def write_then_fail(doc, pending):
            frappe.db.set_value("HD Ticket", doc.name, "priority", "High")
            raise RuntimeError("boom")

        with patch("frappe_helpdesk_essentials.rules.automation.flush_pending", side_effect=write_then_fail):
            automation.execute()
        self.assertEqual(frappe.db.get_value("HD Ticket", ticket.name, "priority"), "Low")

    def test_hours_equal_is_the_one_hour_window_in_memory(self):
        ticket = make_ticket()
        frappe.db.set_value("HD Ticket", ticket.name, "creation", hours_ago(2.5), update_modified=False)
        doc = frappe.get_doc("HD Ticket", ticket.name)
        self.assertTrue(automation._eval_leaf(doc, ["Ticket", "_hours_since_created", "==", "2"]))
        self.assertFalse(automation._eval_leaf(doc, ["Ticket", "_hours_since_created", "==", "5"]))

    def test_hours_since_created_counts_from_creation(self):
        ticket = make_ticket()
        frappe.db.set_value("HD Ticket", ticket.name, "opening_date", add_to_date(now_datetime(), days=-10).date())
        doc = frappe.get_doc("HD Ticket", ticket.name)
        self.assertFalse(automation._eval_leaf(doc, ["Ticket", "_hours_since_created", ">", "48"]))

    def test_automation_templates_have_no_current_user(self):
        ticket = make_ticket()
        make_automation(
            EVERY_TICKET,
            actions=[action("Ticket", "_add_comment", message="Seen by {{ current_user.full_name }}.")],
        )
        automation.execute()
        contents = frappe.get_all(
            "Comment",
            note_filters(ticket.name),
            pluck="content",
        )
        self.assertTrue(contents)
        self.assertFalse([content for content in contents if "Administrator" in content])

    def test_current_user_assignee_is_skipped(self):
        # Run as an agent: if (current_user) were resolved, the ticket would be assigned to them.
        make_agent(AGENT)
        ticket = make_ticket()
        make_automation(EVERY_TICKET, actions=[action("Ticket", "_assignee", "(current_user)")])
        with as_user(AGENT):
            automation.execute()
        self.assertEqual(assignees(ticket.name), [])
