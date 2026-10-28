"""Triggers: what starts a run, every condition key and action category, and the rule hooks."""

from unittest.mock import patch

import frappe
from frappe.desk.form.assign_to import add as assign
from frappe.tests import UnitTestCase

from frappe_helpdesk_extended.common import names
from frappe_helpdesk_extended.common.rules_bridge import (
    claim_created_pass,
    is_created_pass_pending,
    run_deferred_created_pass,
)
from frappe_helpdesk_extended.rules import api as rules_api
from frappe_helpdesk_extended.rules.engine import (
    apply_ctx,
    compare,
    create_communication,
    eval_comment_condition,
    eval_communication_condition,
)
from frappe_helpdesk_extended.rules.jinja import restricted_render_template
from frappe_helpdesk_extended.rules.triggers import process_triggers

from .utils import (
    PREFIX,
    REQUESTER,
    RulesTestCase,
    action,
    add_tag,
    assignees,
    make_agent,
    make_ticket,
    make_trigger,
    patch_hooks,
    receive_email,
    reset_rule_state,
    tags,
)

AGENT = "hdx.rules.agent@example.com"
AGENT2 = "hdx.rules.agent2@example.com"
ON_CREATED = ["Ticket", "_ticket_event", "is", "created"]
ON_UPDATED = ["Ticket", "_ticket_event", "is", "updated"]


def hold_created_pass(ticket):
    return True


def set_status(ticket, status):
    ticket.reload()
    ticket.status = status
    ticket.save(ignore_permissions=True)


class TestCompare(UnitTestCase):
    """The operators, as stored in condition JSON."""

    def test_equality_is_case_insensitive(self):
        self.assertTrue(compare("Open", "==", "open"))
        self.assertTrue(compare("Open", "!=", "Closed"))

    def test_in_and_not_in_take_csv_or_list(self):
        self.assertTrue(compare("High", "in", "Low, High"))
        self.assertTrue(compare("High", "in", ["Low", "High"]))
        self.assertTrue(compare("High", "not in", "Low,Medium"))

    def test_like_is_a_substring_match(self):
        self.assertTrue(compare("Refund please", "like", "refund"))
        self.assertTrue(compare("Hello", "not like", "refund"))

    def test_is_set_and_not_set(self):
        self.assertTrue(compare("x", "is", "set"))
        self.assertTrue(compare(" ", "is", "not set"))

    def test_numeric_comparisons(self):
        self.assertTrue(compare("5", ">", "3"))
        self.assertTrue(compare("3", "<=", "3"))
        self.assertFalse(compare("2", ">=", "3"))

    def test_between(self):
        self.assertTrue(compare("2026-01-15", "between", ["2026-01-01", "2026-01-31"]))
        self.assertFalse(compare("2026-02-15", "between", "2026-01-01,2026-01-31"))

    def test_between_orders_numbers_as_numbers(self):
        self.assertTrue(compare("9", "between", "1,10"))
        self.assertFalse(compare("11", "between", "1,10"))

    def test_dates_order_as_dates(self):
        self.assertTrue(compare("2026-01-05", "<", "2026-02-01", doctype="HD Ticket", fieldname="opening_date"))
        self.assertFalse(compare("2026-03-05", "<", "2026-02-01", doctype="HD Ticket", fieldname="opening_date"))
        self.assertTrue(compare("2026-03-05", ">=", "2026-02-01"))

    def test_values_that_cannot_be_ordered_never_match(self):
        self.assertFalse(compare("abc", "<=", "def"))
        self.assertFalse(compare("", ">=", "0"))

    def test_like_treats_percent_as_a_character(self):
        self.assertTrue(compare("50% off", "like", "50%"))
        self.assertFalse(compare("500 off", "like", "50%"))

    def test_change_operators_need_a_before_value(self):
        self.assertTrue(compare("Open", "changed", None, before_actual="Replied"))
        self.assertFalse(compare("Open", "changed", None, before_actual=None))
        self.assertTrue(compare("Open", "changed_to", "Open", before_actual="Replied"))
        self.assertTrue(compare("Open", "changed_from", "Replied", before_actual="Replied"))
        self.assertTrue(compare("Open", "not_changed", None, before_actual="Open"))
        self.assertTrue(compare("Open", "not_changed_to", "Closed", before_actual="Replied"))
        self.assertTrue(compare("Open", "not_changed_from", "Closed", before_actual="Replied"))

    def test_check_fields_compare_yes_and_no(self):
        self.assertTrue(compare("1", "==", "Yes", doctype="HD Ticket", fieldname=names.SATISFACTION_OFFERED))
        self.assertTrue(compare("0", "==", "No", doctype="HD Ticket", fieldname=names.SATISFACTION_OFFERED))


class TestLeafConditionsWithIntLinkValues(UnitTestCase):
    """Link values can arrive as a different type than the ticket's name and still match."""

    def setUp(self):
        self.ticket = frappe._dict(name="1508564")

    def communication(self, reference_name, direction="Received"):
        return frappe._dict(reference_doctype="HD Ticket", reference_name=reference_name, sent_or_received=direction)

    def test_received_communication_matches_int_reference_name(self):
        communication = self.communication(1508564)
        self.assertTrue(eval_communication_condition(self.ticket, "received", communication=communication))

    def test_added_communication_matches_int_reference_name(self):
        communication = self.communication(1508564)
        self.assertTrue(eval_communication_condition(self.ticket, "added", communication=communication))

    def test_communication_for_another_ticket_is_rejected(self):
        communication = self.communication(999)
        self.assertFalse(eval_communication_condition(self.ticket, "received", communication=communication))

    def test_added_comment_matches_int_reference_ticket(self):
        comment = frappe._dict(reference_ticket=1508564)
        self.assertTrue(eval_comment_condition(self.ticket, "added", comment=comment))


class TestTriggerEvents(RulesTestCase):
    def test_first_communication_runs_the_created_pass(self):
        """Helpdesk inserts a new ticket's first Communication itself, and that starts the created pass."""
        make_trigger([ON_CREATED], actions=[add_tag("created")])
        ticket = make_ticket()
        self.assertIn("created", tags(ticket.name))

    def test_later_emails_do_not_rerun_the_created_pass(self):
        make_trigger([ON_CREATED], actions=[add_tag("created")])
        ticket = make_ticket()
        frappe.db.set_value("HD Ticket", ticket.name, "_user_tags", "")
        receive_email(ticket)
        self.assertNotIn("created", tags(ticket.name))

    def test_save_runs_the_updated_pass_with_change_operators(self):
        make_trigger(
            [ON_UPDATED, "and", ["Ticket", "priority", "changed_to", "High"]],
            actions=[add_tag("escalated")],
        )
        ticket = make_ticket(priority="Low")
        ticket.reload()
        ticket.priority = "High"
        ticket.save(ignore_permissions=True)
        self.assertIn("escalated", tags(ticket.name))

    def test_customer_reply_pass_sees_the_email(self):
        make_trigger(
            [
                ["Ticket", "_communication", "is", "received"],
                "and",
                ["Ticket", "_communication_text", "like", "refund"],
            ],
            actions=[add_tag("refund-reply")],
        )
        ticket = make_ticket()
        receive_email(ticket, content="<p>first</p>")
        receive_email(ticket, content="<p>I want a refund</p>")
        self.assertIn("refund-reply", tags(ticket.name))

    def test_comment_pass_sees_the_comment(self):
        make_trigger(
            [["Ticket", "_comment", "is", "added"], "and", ["Ticket", "_comment_text", "like", "vip"]],
            actions=[add_tag("vip-note")],
        )
        ticket = make_ticket()
        frappe.get_doc(
            {"doctype": "HD Ticket Comment", "reference_ticket": ticket.name, "content": "<p>VIP customer</p>"}
        ).insert(ignore_permissions=True)
        self.assertIn("vip-note", tags(ticket.name))

    def test_manual_assignment_runs_a_pass_that_sees_the_change(self):
        make_agent(AGENT)
        make_trigger([["Ticket", "_assignee", "changed_to", AGENT]], actions=[add_tag("assigned-to-agent")])
        ticket = make_ticket()
        reset_rule_state()
        assign({"doctype": "HD Ticket", "name": ticket.name, "assign_to": [AGENT]})
        self.assertIn("assigned-to-agent", tags(ticket.name))

    def test_triggers_chain_within_one_run(self):
        make_trigger([["Ticket", "_tags", "in", "first"]], actions=[add_tag("second")], label="second")
        make_trigger([["Ticket", "priority", "==", "High"]], actions=[add_tag("first")], label="first")
        ticket = make_ticket()
        ticket.reload()
        ticket.priority = "High"
        ticket.save(ignore_permissions=True)
        self.assertTrue({"first", "second"} <= tags(ticket.name))

    def test_disabled_trigger_does_not_run(self):
        make_trigger([["Ticket", "priority", "==", "High"]], actions=[add_tag("never")], disabled=1)
        ticket = make_ticket(priority="High")
        ticket.reload()
        ticket.save(ignore_permissions=True)
        self.assertNotIn("never", tags(ticket.name))


class TestConditionKeys(RulesTestCase):
    def fires_on(self, ticket, meet_all=None, meet_any=None):
        """Whether a trigger with these conditions fires on an updated pass of `ticket`."""
        make_trigger(meet_all, meet_any, actions=[add_tag("hit")], label="probe")
        process_triggers(frappe.get_doc("HD Ticket", ticket.name), event="updated")
        fired = "hit" in tags(ticket.name)
        frappe.db.set_value("HD Ticket", ticket.name, "_user_tags", "")
        frappe.db.delete(names.TRIGGER, {"trigger_name": f"{PREFIX}probe"})
        frappe.db.delete(names.TRIGGER_CATEGORY, {"category_name": f"{PREFIX}probe"})
        reset_rule_state()
        return fired

    def test_assignee_keys_read_helpdesk_assignment(self):
        make_agent(AGENT)
        make_agent(AGENT2)
        ticket = make_ticket()
        assign({"doctype": "HD Ticket", "name": ticket.name, "assign_to": [AGENT, AGENT2]})
        self.assertTrue(self.fires_on(ticket, [["Ticket", "_assignee", "==", AGENT2]]))
        self.assertTrue(self.fires_on(ticket, [["Ticket", "_assignee", "is", "set"]]))
        self.assertFalse(self.fires_on(ticket, [["Ticket", "_assignee", "!=", AGENT]]))

    def test_requester_sentinel_on_assignee(self):
        ticket = make_ticket()
        self.assertFalse(self.fires_on(ticket, [["Ticket", "_assignee", "==", "(requester)"]]))

    def test_tags_in_and_not_in(self):
        ticket = make_ticket()
        frappe.db.set_value("HD Ticket", ticket.name, "_user_tags", "a,b")
        self.assertTrue(self.fires_on(ticket, [["Ticket", "_tags", "in", "b,c"]]))
        frappe.db.set_value("HD Ticket", ticket.name, "_user_tags", "a,b")
        self.assertTrue(self.fires_on(ticket, [["Ticket", "_tags", "not in", "c"]]))

    def test_status_order_comparison(self):
        ticket = make_ticket()
        self.assertTrue(self.fires_on(ticket, [["Ticket", "status", "<", "Closed"]]))

    def test_requester_customer_and_contact_fields(self):
        customer = frappe.get_doc({"doctype": "HD Customer", "customer_name": f"{PREFIX}Acme", "domain": "acme.test"})
        customer.insert(ignore_permissions=True)
        ticket = make_ticket(customer=customer.name)
        self.assertTrue(self.fires_on(ticket, [["Requester", "domain", "==", "acme.test"]]))
        contact = frappe.db.get_value("HD Ticket", ticket.name, "contact")
        if contact:
            email = frappe.db.get_value("Contact", contact, "email_id")
            self.assertTrue(self.fires_on(ticket, [["Requester", "contact.email_id", "==", email]]))

    def test_current_user_sentinels(self):
        ticket = make_ticket()
        self.assertTrue(self.fires_on(ticket, [["Current User", "_current_user", "!=", "(agent)"]]))

    def test_meet_any_and_nested_groups(self):
        ticket = make_ticket(priority="Low")
        is_low = ["Ticket", "priority", "==", "Low"]
        is_high = ["Ticket", "priority", "==", "High"]
        self.assertTrue(self.fires_on(ticket, meet_any=[is_high, "or", is_low]))
        self.assertTrue(self.fires_on(ticket, [["Ticket", "status", "==", "Open"], "and", [is_low, "or", is_high]]))

    def test_unknown_category_is_refused_on_save_and_never_matches(self):
        with self.assertRaises(frappe.ValidationError):
            make_trigger([["Nonexistent", "x", "==", "y"]], actions=[add_tag("unknown")], label="unknown")
        ticket = make_ticket()
        make_trigger(
            [["Nonexistent", "x", "==", "y"]], actions=[add_tag("unknown")], label="legacy", skip_validation=True
        )
        process_triggers(frappe.get_doc("HD Ticket", ticket.name), event="updated")
        self.assertNotIn("unknown", tags(ticket.name))


class TestActions(RulesTestCase):
    def fire(self, *actions, ticket=None):
        ticket = ticket or make_ticket()
        make_trigger([ON_UPDATED], actions=list(actions), label="act")
        process_triggers(frappe.get_doc("HD Ticket", ticket.name), event="updated")
        return ticket

    def test_set_field_and_status_timestamps(self):
        ticket = self.fire(action("Ticket", "priority", "High"), action("Ticket", "status", "Resolved"))
        row = frappe.db.get_value(
            "HD Ticket",
            ticket.name,
            ["priority", "status", "status_category", names.SOLVED_ON, names.STATUS_CHANGED_ON],
            as_dict=True,
        )
        self.assertEqual((row.priority, row.status, row.status_category), ("High", "Resolved", "Resolved"))
        self.assertTrue(row[names.SOLVED_ON] and row[names.STATUS_CHANGED_ON])

    def test_closing_without_a_solve_counts_as_direct_close(self):
        ticket = self.fire(action("Ticket", "status", "Closed"))
        row = frappe.db.get_value("HD Ticket", ticket.name, [names.DIRECT_CLOSED_ON, names.SOLVED_ON], as_dict=True)
        self.assertTrue(row[names.DIRECT_CLOSED_ON])
        self.assertEqual(row[names.DIRECT_CLOSED_ON], row[names.SOLVED_ON])

    def test_protected_fields_are_refused_on_save_and_not_written(self):
        for protected in (names.SOLVED_ON, "_assign"):
            with self.subTest(field=protected), self.assertRaises(frappe.ValidationError):
                make_trigger([ON_UPDATED], actions=[action("Ticket", protected, "x")], label=f"bad {protected}")
        ticket = make_ticket()
        make_trigger(
            [ON_UPDATED],
            actions=[action("Ticket", names.SOLVED_ON, "2020-01-01 00:00:00"), action("Ticket", "_assign", "[]")],
            label="legacy protected",
            skip_validation=True,
        )
        process_triggers(frappe.get_doc("HD Ticket", ticket.name), event="updated")
        self.assertFalse(frappe.db.get_value("HD Ticket", ticket.name, names.SOLVED_ON))

    def test_unknown_field_and_action_category_are_refused_on_save(self):
        for bad_action in (action("Ticket", "no_such_field", "x"), action("AI Triage", "sentiment", "Negative")):
            with self.subTest(action=bad_action), self.assertRaises(frappe.ValidationError):
                make_trigger([ON_UPDATED], actions=[bad_action], label="bad action")

    def test_tags_add_and_remove(self):
        ticket = make_ticket()
        frappe.db.set_value("HD Ticket", ticket.name, "_user_tags", "keep,drop")
        self.fire(action("Ticket", "_add_tags", "new"), action("Ticket", "_remove_tags", "DROP"), ticket=ticket)
        self.assertEqual(tags(ticket.name), {"keep", "new"})

    def test_assignee_action_replaces_assignees_through_todo(self):
        make_agent(AGENT)
        make_agent(AGENT2)
        ticket = make_ticket()
        assign({"doctype": "HD Ticket", "name": ticket.name, "assign_to": [AGENT2]})
        reset_rule_state()
        self.fire(action("Ticket", "_assignee", AGENT), ticket=ticket)
        self.assertEqual(assignees(ticket.name), [AGENT])
        self.assertTrue(
            frappe.db.exists("ToDo", {"reference_name": ticket.name, "allocated_to": AGENT, "status": "Open"})
        )

    def test_unassign(self):
        make_agent(AGENT)
        ticket = make_ticket()
        assign({"doctype": "HD Ticket", "name": ticket.name, "assign_to": [AGENT]})
        reset_rule_state()
        self.fire(action("Ticket", "_assignee", "-"), ticket=ticket)
        self.assertEqual(assignees(ticket.name), [])

    def test_add_comment_renders_jinja(self):
        ticket = self.fire(action("Ticket", "_add_comment", message="<p>Hi {{ ticket.subject }}</p>"))
        content = frappe.db.get_value("HD Ticket Comment", {"reference_ticket": ticket.name}, "content")
        self.assertIn(f"{PREFIX}ticket", content)

    def test_autoreply_and_notify_by_send_mail(self):
        with patch("frappe_helpdesk_extended.rules.engine.create_communication") as send:
            ticket = self.fire(
                action("Ticket", "_autoreply", message="<p>Thanks</p>"),
                action("Notify By", "user_email", "Requester", subject="Update", message="<p>Hello</p>"),
            )
        recipients = [call.args[3] for call in send.call_args_list]
        self.assertEqual(recipients, [[REQUESTER], [REQUESTER]])
        self.assertEqual(send.call_args_list[0].args[0], f"Re: {ticket.subject}")

    def test_rule_email_threads_like_an_agent_reply(self):
        """In-Reply-To skips newer communications without a Message-Id, such as portal replies.

        The rule email gets a Message-Id of its own.
        """
        ticket = make_ticket()
        threadable = receive_email(ticket)
        frappe.db.set_value("Communication", threadable.name, "message_id", "parent@example.com")
        receive_email(ticket, content="<p>portal reply</p>")

        with patch("frappe_helpdesk_extended.rules.engine.frappe.sendmail") as sendmail:
            create_communication("Update", "<p>Hello</p>", ticket, [REQUESTER], deferred=False)

        sendmail_kwargs = sendmail.call_args.kwargs
        self.assertEqual(sendmail_kwargs["in_reply_to"], threadable.name)
        sent = frappe.db.get_value(
            "Communication", sendmail_kwargs["communication"], ["in_reply_to", "message_id"], as_dict=True
        )
        self.assertEqual(sent.in_reply_to, threadable.name)
        self.assertEqual(sent.message_id, sendmail_kwargs["message_id"])
        self.assertTrue(sent.message_id)

    def test_requester_action_writes_the_customer(self):
        customer = frappe.get_doc({"doctype": "HD Customer", "customer_name": f"{PREFIX}Beta"}).insert(
            ignore_permissions=True
        )
        ticket = make_ticket(customer=customer.name)
        self.fire(action("Requester", "domain", "beta.test"), ticket=ticket)
        self.assertEqual(frappe.db.get_value("HD Customer", customer.name, "domain"), "beta.test")


class TestRuleHooks(RulesTestCase):
    def test_held_created_pass_runs_once_when_released(self):
        make_trigger([ON_CREATED], actions=[add_tag("created")])
        with patch_hooks(hdx_defer_created_pass=[f"{__name__}.hold_created_pass"]):
            ticket = make_ticket()
        self.assertNotIn("created", tags(ticket.name))
        self.assertTrue(is_created_pass_pending(ticket.name))

        reset_rule_state()
        self.assertTrue(run_deferred_created_pass(ticket.name))
        self.assertIn("created", tags(ticket.name))
        self.assertFalse(claim_created_pass(ticket.name))

    def test_released_without_firing(self):
        ticket = make_ticket()
        frappe.db.set_value("HD Ticket", ticket.name, names.CREATED_PASS_PENDING, 1)
        self.assertTrue(run_deferred_created_pass(ticket.name, fire=False))
        self.assertFalse(is_created_pass_pending(ticket.name))


class TestStatusTimestamps(RulesTestCase):
    def test_new_ticket_gets_a_status_change_time(self):
        ticket = make_ticket()
        self.assertTrue(frappe.db.get_value("HD Ticket", ticket.name, names.STATUS_CHANGED_ON))

    def test_resolving_stamps_solved_on(self):
        ticket = make_ticket()
        set_status(ticket, "Resolved")
        row = frappe.db.get_value("HD Ticket", ticket.name, [names.SOLVED_ON, names.DIRECT_CLOSED_ON], as_dict=True)
        self.assertTrue(row[names.SOLVED_ON])
        self.assertFalse(row[names.DIRECT_CLOSED_ON])

    def test_closing_after_solving_is_not_a_direct_close(self):
        ticket = make_ticket()
        set_status(ticket, "Resolved")
        set_status(ticket, "Closed")
        self.assertFalse(frappe.db.get_value("HD Ticket", ticket.name, names.DIRECT_CLOSED_ON))


class TestRunFailures(RulesTestCase):
    def test_a_failed_run_is_logged_and_its_writes_undone(self):
        ticket = make_ticket(priority="Low")
        make_trigger([ON_UPDATED], actions=[add_tag("x")], label="failing")

        def write_then_fail(doc, pending):
            frappe.db.set_value("HD Ticket", doc.name, "priority", "High")
            raise RuntimeError("boom")

        error_log = {"method": f"Triggers: run failed on ticket {ticket.name} (updated)"}
        logs_before = frappe.db.count("Error Log", error_log)
        with patch("frappe_helpdesk_extended.rules.triggers.flush_pending", side_effect=write_then_fail):
            process_triggers(frappe.get_doc("HD Ticket", ticket.name), event="updated")
        self.assertEqual(frappe.db.get_value("HD Ticket", ticket.name, "priority"), "Low")
        self.assertEqual(frappe.db.count("Error Log", error_log), logs_before + 1)


class TestTemplates(RulesTestCase):
    def test_a_template_that_fails_renders_nothing(self):
        ticket = make_ticket()
        self.assertEqual(apply_ctx("Hello {{ ticket.subject", ticket), "")

    def test_templates_cannot_reach_frappe_or_include_files(self):
        self.assertEqual(restricted_render_template("{{ frappe.get_doc('User', 'Administrator') }}x", {}), "x")
        with self.assertRaises(Exception):
            restricted_render_template('{% include "templates/emails/account_deletion_notification.html" %}', {})


class TestTriggerListEndpoints(RulesTestCase):
    def test_unknown_triggers_and_categories_are_refused(self):
        trigger = make_trigger([ON_UPDATED], actions=[add_tag("x")], label="listed")
        with self.assertRaises(frappe.ValidationError):
            rules_api.move_to_category(trigger.trigger_category, ["no-such-trigger"])
        with self.assertRaises(frappe.ValidationError):
            rules_api.reorder_triggers([{"id": "no-such-category", "order": 1, "triggers": []}])
        with self.assertRaises(frappe.ValidationError):
            rules_api.reorder_triggers(
                [{"id": trigger.trigger_category, "order": 1, "triggers": [{"name": "no-such-trigger", "order": 1}]}]
            )
