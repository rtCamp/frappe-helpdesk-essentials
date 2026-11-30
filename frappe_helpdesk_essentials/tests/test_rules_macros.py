"""Macros: validation, preview, applying one or in bulk, assignment through assign_to, and permissions."""

from unittest.mock import patch

import frappe
from helpdesk.utils import is_agent_manager

from frappe_helpdesk_essentials.common import names, permissions
from frappe_helpdesk_essentials.helpdesk_essentials.doctype.hdx_macro.hdx_macro import has_permission
from frappe_helpdesk_essentials.rules import macros

from .utils import (
    PREFIX,
    RulesTestCase,
    action,
    add_tag,
    as_user,
    assignees,
    macro_action,
    make_agent,
    make_macro,
    make_team,
    make_ticket,
    make_trigger,
    note_filters,
    patch_hooks,
    reset_rule_state,
    tags,
)

AGENT = f"{PREFIX}macro.agent@example.com"
AGENT2 = f"{PREFIX}macro.agent2@example.com"
MANAGER = f"{PREFIX}macro.manager@example.com"
TEAM = f"{PREFIX}macro_team"
OTHER_TEAM = f"{PREFIX}macro_other_team"


def apply_with_response(macro, ticket):
    """Apply the macro with its own response, as the bulk job does for each ticket."""
    macros._apply_macro_to_ticket(frappe.get_doc(names.MACRO, macro.name), frappe.get_doc("HD Ticket", ticket.name))


def record_before_apply(ticket, macro=None, field_updates=None, source=None):
    frappe.flags.hdx_probe_before = (ticket.name, source)


class TestMacroValidation(RulesTestCase):
    def test_needs_an_action_or_a_response(self):
        with self.assertRaises(frappe.ValidationError):
            make_macro()

    def test_sensitive_and_unknown_fields_are_refused(self):
        for field in ("sla", "_assign", names.SOLVED_ON, "customer", "entry_point", "utm_source", "no_such_field"):
            with self.subTest(field=field), self.assertRaises(frappe.ValidationError):
                make_macro([macro_action(field, "x")])

    def test_select_value_must_be_an_option(self):
        with self.assertRaises(frappe.ValidationError):
            make_macro([macro_action("priority", "Nope")])
        self.assertTrue(make_macro([macro_action("priority", "High")]).name)

    def test_a_link_value_must_exist(self):
        for field in ("ticket_type", "agent_group"):
            with self.subTest(field=field), self.assertRaises(frappe.ValidationError):
                make_macro([macro_action(field, "No such record")])
        self.assertTrue(make_macro([macro_action("ticket_type", "Unspecified")]).name)

    def test_duplicate_field_is_refused(self):
        with self.assertRaises(frappe.ValidationError):
            make_macro([macro_action("priority", "High"), macro_action("PRIORITY", "Low")])

    def test_team_scope_needs_a_team(self):
        with self.assertRaises(frappe.ValidationError):
            make_macro([macro_action("priority", "High")], scope="Team")

    def test_a_deactivated_agent_cannot_use_or_manage_macros(self):
        make_agent(AGENT, roles=("Agent", "Agent Manager"))
        self.assertTrue(permissions.is_agent(AGENT) and is_agent_manager(AGENT))
        frappe.db.set_value("HD Agent", AGENT, "is_active", 0)
        self.assertFalse(permissions.is_agent(AGENT) or is_agent_manager(AGENT))

    def test_leaving_team_scope_drops_the_teams(self):
        make_agent(AGENT)
        make_team(TEAM, [AGENT])
        macro = make_macro([macro_action("priority", "High")], scope="Team", teams=[TEAM])
        macro.available_for = "Global"
        macro.save()
        self.assertEqual(frappe.get_doc(names.MACRO, macro.name).teams, [])

    def test_empty_response_is_refused(self):
        with self.assertRaises(frappe.ValidationError):
            make_macro(has_response=1, response="<p> </p>")

    # Assignment goes through Frappe's assign_to, which takes any number of users.
    def test_assignee_accepts_several_users(self):
        make_agent(AGENT)
        make_agent(AGENT2)
        self.assertTrue(make_macro([macro_action("_assignee", f"{AGENT},{AGENT2}")]).name)

    def test_assignee_accepts_a_json_list(self):
        make_agent(AGENT)
        self.assertTrue(make_macro([macro_action("_assignee", f'["{AGENT}"]')]).name)

    def test_me_sentinel_is_never_validated_at_save(self):
        self.assertTrue(make_macro([macro_action("_assignee", macros.ME_SENTINEL)]).name)

    def test_unknown_assignee_is_refused(self):
        with self.assertRaises(frappe.ValidationError):
            make_macro([macro_action("_assignee", "nobody@example.invalid")])


class TestMacroApply(RulesTestCase):
    def test_fields_tags_and_response(self):
        ticket = make_ticket(priority="Low")
        macro = make_macro(
            [macro_action("priority", "High"), macro_action("_add_tags", "macro-tag")],
            has_response=1,
            response_type="Comment",
            response="<p>Hi {{ ticket.subject }}</p>",
        )
        apply_with_response(macro, ticket)
        self.assertEqual(frappe.db.get_value("HD Ticket", ticket.name, "priority"), "High")
        self.assertIn("macro-tag", tags(ticket.name))
        comments = frappe.get_all(
            "Comment",
            filters=note_filters(ticket.name),
            pluck="content",
        )
        self.assertTrue(any(ticket.subject in content for content in comments))

    def test_tags_survive_a_trigger_fired_by_the_same_macro(self):
        # The macro's tags are written before the ticket save; a trigger the save fires must build on them.
        make_trigger([["Ticket", "priority", "==", "High"]], actions=[add_tag("from-trigger")])
        ticket = make_ticket(priority="Low")
        macro = make_macro([macro_action("priority", "High"), macro_action("_add_tags", "from-macro")])
        macros.submit_ticket_changes(ticket.name, macro_name=macro.name)
        self.assertTrue({"from-macro", "from-trigger"} <= tags(ticket.name))

    def test_set_tags(self):
        for value, expected in (("fresh", {"fresh"}), ("", set())):
            with self.subTest(value=value):
                ticket = make_ticket()
                frappe.db.set_value("HD Ticket", ticket.name, "_user_tags", "old,other")
                macro = make_macro([macro_action("_set_tags", value)], label=f"set {value or 'none'}")
                macros.submit_ticket_changes(ticket.name, macro_name=macro.name)
                self.assertEqual(tags(ticket.name), expected)

    def test_assignee_replaces_assignment_through_assign_to(self):
        make_agent(AGENT)
        make_agent(AGENT2)
        ticket = make_ticket()
        assign_one = make_macro([macro_action("_assignee", AGENT)], label="one")
        assign_two = make_macro([macro_action("_assignee", f"{AGENT},{AGENT2}")], label="two")

        macros.submit_ticket_changes(ticket.name, macro_name=assign_one.name)
        self.assertEqual(assignees(ticket.name), [AGENT])

        macros.submit_ticket_changes(ticket.name, macro_name=assign_two.name)
        self.assertEqual(sorted(assignees(ticket.name)), sorted([AGENT, AGENT2]))
        open_todos = frappe.get_all(
            "ToDo",
            filters={"reference_type": "HD Ticket", "reference_name": ticket.name, "status": "Open"},
            pluck="allocated_to",
        )
        self.assertEqual(sorted(open_todos), sorted([AGENT, AGENT2]))

    def test_me_is_whoever_applies(self):
        make_agent(AGENT)
        ticket = make_ticket()
        macro = make_macro([macro_action("_assignee", macros.ME_SENTINEL)])
        with as_user(AGENT):
            macros.submit_ticket_changes(ticket.name, macro_name=macro.name)
        self.assertEqual(assignees(ticket.name), [AGENT])

    def test_field_updates_override_the_macro(self):
        ticket = make_ticket(priority="Low")
        macro = make_macro([macro_action("priority", "High")])
        macros.submit_ticket_changes(
            ticket.name, macro_name=macro.name, field_updates=[macro_action("priority", "Medium")]
        )
        self.assertEqual(frappe.db.get_value("HD Ticket", ticket.name, "priority"), "Medium")

    def test_field_updates_cannot_touch_sensitive_fields(self):
        ticket = make_ticket()
        macro = make_macro([macro_action("priority", "High")])
        with self.assertRaises(frappe.ValidationError):
            macros.submit_ticket_changes(
                ticket.name, macro_name=macro.name, field_updates=[macro_action("_assign", "[]")]
            )

    def test_override_values_must_name_existing_users_before_anything_is_written(self):
        for override in (macro_action("_assignee", "nobody@example.invalid"), macro_action("_add_follower", "")):
            with self.subTest(override=override):
                ticket = make_ticket(priority="Low")
                macro = make_macro([macro_action("priority", "High")], label=f"override {override['field']}")
                with self.assertRaises(frappe.ValidationError):
                    macros.submit_ticket_changes(ticket.name, macro_name=macro.name, field_updates=[override])
                self.assertEqual(frappe.db.get_value("HD Ticket", ticket.name, "priority"), "Low")

    def test_bulk_apply_is_capped(self):
        macro = make_macro([macro_action("priority", "High")], label="bulk cap")
        with self.assertRaises(frappe.ValidationError):
            macros.apply_macro_bulk(macro.name, [str(n) for n in range(macros.BULK_MACRO_MAX_TICKETS + 1)])

    def test_closed_ticket_and_disabled_macro_are_refused(self):
        ticket = make_ticket()
        macro = make_macro([macro_action("priority", "High")])
        frappe.db.set_value(names.MACRO, macro.name, "enabled", 0)
        with self.assertRaises(frappe.ValidationError):
            macros.submit_ticket_changes(ticket.name, macro_name=macro.name)

        frappe.db.set_value(names.MACRO, macro.name, "enabled", 1)
        frappe.db.set_value("HD Ticket", ticket.name, "status", "Closed")
        with self.assertRaises(frappe.PermissionError):
            macros.submit_ticket_changes(ticket.name, macro_name=macro.name)

    def test_preview_does_not_write(self):
        ticket = make_ticket(priority="Low")
        macro = make_macro(
            [macro_action("priority", "High"), macro_action("_assignee", macros.ME_SENTINEL)],
            has_response=1,
            response="<p>{{ ticket.priority }}</p>",
        )
        preview = macros.preview_macro(macro.name, ticket.name)
        updates = {update["field"]: update for update in preview["field_updates"]}
        self.assertEqual(updates["priority"]["new_value"], "High")
        self.assertIn("_assignee", updates)
        self.assertIn("High", preview["response"])
        self.assertEqual(frappe.db.get_value("HD Ticket", ticket.name, "priority"), "Low")

    def test_get_macro_actions_reports_the_assignee(self):
        make_agent(AGENT)
        macro = make_macro(
            [macro_action("priority", "High"), macro_action("_assignee", AGENT), macro_action("_add_tags", "x")]
        )
        result = macros.get_macro_actions(macro.name)
        actions = {macro_row["field"]: macro_row for macro_row in result["actions"]}
        self.assertEqual(set(actions), {"priority", "_assignee"})
        self.assertEqual(actions["_assignee"]["value"], AGENT)

    def test_before_apply_hook(self):
        ticket = make_ticket()
        macro = make_macro([macro_action("priority", "High")])
        with patch_hooks(hdx_macro_before_apply=[f"{__name__}.record_before_apply"]):
            macros.submit_ticket_changes(ticket.name, macro_name=macro.name)
        self.assertEqual(frappe.flags.hdx_probe_before, (ticket.name, "submit"))

    def test_bulk_chunk_applies_each_ticket_and_reports(self):
        open_ticket, closed_ticket = make_ticket("open", priority="Low"), make_ticket("closed")
        frappe.db.set_value("HD Ticket", closed_ticket.name, "status", "Closed")
        macro = make_macro([macro_action("priority", "High")])
        with patch("frappe.db.commit"), patch("frappe.publish_realtime") as publish:
            macros._process_macro_chunk(
                macro.name, [open_ticket.name, closed_ticket.name], user="Administrator", bulk_id=frappe.generate_hash()
            )
        self.assertEqual(frappe.db.get_value("HD Ticket", open_ticket.name, "priority"), "High")
        event, payload = publish.call_args.args[:2]
        self.assertEqual(event, "hdx:bulk_macro_chunk_complete")
        self.assertEqual((payload["success_count"], payload["failed_count"]), (1, 1))
        self.assertEqual(payload["failed_ticket_ids"], [closed_ticket.name])

    def test_a_bulk_chunk_that_runs_again_skips_what_it_did(self):
        ticket = make_ticket()
        macro = make_macro(
            [macro_action("priority", "High")], has_response=1, response_type="Comment", response="<p>once</p>"
        )
        bulk_id = frappe.generate_hash()
        with patch("frappe.db.commit"), patch("frappe.publish_realtime"):
            for _ in range(2):
                macros._process_macro_chunk(macro.name, [ticket.name], user="Administrator", bulk_id=bulk_id)
                reset_rule_state()
        self.assertEqual(
            frappe.db.count("Comment", note_filters(ticket.name)),
            1,
        )


class TestMacroPermissions(RulesTestCase):
    def setUp(self):
        super().setUp()
        make_agent(AGENT)
        make_agent(AGENT2)
        make_agent(MANAGER, roles=("Agent", "Agent Manager"))
        make_team(TEAM, [AGENT])
        make_team(OTHER_TEAM, [AGENT2])
        self.global_macro = make_macro([macro_action("priority", "High")], label="global")
        self.team_macro = make_macro([macro_action("priority", "High")], label="team", scope="Team", teams=[TEAM])
        with as_user(AGENT2):
            self.personal_macro = make_macro([macro_action("priority", "High")], label="personal", scope="Personal")

    def visible(self, user):
        with as_user(user):
            return set(frappe.get_list(names.MACRO, filters={"title": ["like", f"{PREFIX}%"]}, pluck="name"))

    def test_agents_read_global_their_teams_and_their_own(self):
        self.assertEqual(self.visible(AGENT), {self.global_macro.name, self.team_macro.name})
        self.assertEqual(self.visible(AGENT2), {self.global_macro.name, self.personal_macro.name})
        self.assertEqual(
            self.visible(MANAGER), {self.global_macro.name, self.team_macro.name, self.personal_macro.name}
        )
        self.assertTrue(has_permission(self.team_macro, "read", AGENT))
        self.assertFalse(has_permission(self.team_macro, "read", AGENT2))
        self.assertFalse(has_permission(self.personal_macro, "read", AGENT))
        self.assertTrue(has_permission(self.global_macro, "select", AGENT))
        self.assertTrue(has_permission(self.team_macro, "print", AGENT))
        self.assertFalse(has_permission(self.team_macro, "select", AGENT2))

    def test_only_managers_write_shared_macros(self):
        self.assertFalse(has_permission(self.global_macro, "write", AGENT))
        self.assertFalse(has_permission(self.team_macro, "write", AGENT))
        self.assertTrue(has_permission(self.global_macro, "write", MANAGER))
        self.assertTrue(has_permission(self.personal_macro, "write", AGENT2))
        self.assertTrue(has_permission(self.personal_macro, "delete", AGENT2))

    def test_agents_cannot_create_or_promote_to_a_shared_scope(self):
        with as_user(AGENT), self.assertRaises(frappe.PermissionError):
            make_macro([macro_action("priority", "High")], label="sneaky")

        self.personal_macro.available_for = "Global"
        with as_user(AGENT2), self.assertRaises(frappe.PermissionError):
            self.personal_macro.save()

    def test_making_a_macro_personal_hands_it_to_the_editor(self):
        with as_user(MANAGER):
            macro = frappe.get_doc(names.MACRO, self.global_macro.name)
            macro.available_for = "Personal"
            macro.save()
        self.assertEqual(frappe.db.get_value(names.MACRO, macro.name, "owner"), MANAGER)

    def test_a_manager_editing_a_personal_macro_does_not_take_it(self):
        with as_user(MANAGER):
            macro = frappe.get_doc(names.MACRO, self.personal_macro.name)
            macro.description = "tidied by a manager"
            macro.save()
        self.assertEqual(frappe.db.get_value(names.MACRO, macro.name, "owner"), AGENT2)
        self.assertIn(macro.name, self.visible(AGENT2))

    def test_customers_get_nothing(self):
        self.assertFalse(has_permission(self.global_macro, "read", "Guest"))


class TestMacroAllAtOnce(RulesTestCase):
    """A macro's changes and its message go out in one request and one trigger run that sees all of them."""

    def setUp(self):
        super().setUp()
        make_agent(AGENT)
        # Test sites have no outgoing email account, so replies must not be sent as the agent.
        frappe.db.set_single_value("HD Settings", "enable_reply_email_via_agent", 0)
        self.ticket = make_ticket()
        self.macro = make_macro(
            [
                macro_action("priority", "High"),
                macro_action("_add_tags", "escalated"),
                macro_action("_assignee", AGENT),
            ],
            label="all at once",
            has_response=1,
            response="<p>Escalated</p>",
        )
        updated = ["Ticket", "_ticket_event", "is", "updated"]
        macro_changes = [
            ["Ticket", "priority", "==", "High"],
            ["Ticket", "_tags", "in", "escalated"],
            ["Ticket", "_assignee", "==", AGENT],
        ]
        make_trigger(
            [updated, ["Ticket", "_communication", "is", "sent"], *macro_changes],
            actions=[add_tag("saw-reply-and-changes")],
            label="reply and changes",
        )
        make_trigger([updated, *macro_changes], actions=[add_tag("saw-changes")], label="changes")
        # Adds one comment per run, so counting the comments counts the runs.
        make_trigger(
            [updated],
            actions=[action("Ticket", "_add_comment", message="<p>run marker</p>")],
            label="count runs",
        )

    def trigger_runs(self):
        return frappe.db.count(
            "Comment",
            note_filters(self.ticket.name, content=["like", "%run marker%"]),
        )

    def test_submit_sends_the_reply_with_the_changes(self):
        macros.submit_ticket_changes(
            self.ticket.name,
            macro_name=self.macro.name,
            reply={"message": "<p>Edited</p>", "to": self.ticket.raised_by},
        )
        self.assertTrue({"saw-reply-and-changes", "saw-changes", "escalated"} <= tags(self.ticket.name))
        self.assertEqual(assignees(self.ticket.name), [AGENT])
        self.assertTrue(
            frappe.db.exists("Communication", {"reference_name": self.ticket.name, "content": "<p>Edited</p>"})
        )
        self.assertEqual(self.trigger_runs(), 1)

    def test_submit_adds_a_comment_with_the_changes(self):
        macros.submit_ticket_changes(self.ticket.name, macro_name=self.macro.name, comment={"content": "<p>Note</p>"})
        self.assertIn("saw-changes", tags(self.ticket.name))
        self.assertTrue(
            frappe.db.exists(
                "Comment",
                note_filters(self.ticket.name, content="<p>Note</p>"),
            )
        )
        self.assertEqual(self.trigger_runs(), 1)

    def test_fields_changed_by_hand_after_staging_are_left_alone(self):
        """The agent changed the priority after picking the macro; their value wins."""
        frappe.db.set_value("HD Ticket", self.ticket.name, "priority", "Low")
        macros.submit_ticket_changes(
            self.ticket.name,
            macro_name=self.macro.name,
            comment={"content": "<p>Note</p>"},
            skip_fields=["priority"],
        )
        self.assertEqual(frappe.db.get_value("HD Ticket", self.ticket.name, "priority"), "Low")
        self.assertIn("escalated", tags(self.ticket.name))
        self.assertEqual(assignees(self.ticket.name), [AGENT])

    def test_a_macro_with_its_response_in_one_request(self):
        apply_with_response(self.macro, self.ticket)
        self.assertTrue({"saw-reply-and-changes", "saw-changes"} <= tags(self.ticket.name))
        self.assertEqual(self.trigger_runs(), 1)

    def test_changes_without_a_message_see_the_assignee_and_tags(self):
        macros.submit_ticket_changes(self.ticket.name, macro_name=self.macro.name)
        found = tags(self.ticket.name)
        self.assertIn("saw-changes", found)
        self.assertNotIn("saw-reply-and-changes", found)

    def test_reply_and_comment_together_are_refused(self):
        with self.assertRaises(frappe.ValidationError):
            macros.submit_ticket_changes(
                self.ticket.name, macro_name=self.macro.name, reply={"message": "a"}, comment={"content": "b"}
            )
