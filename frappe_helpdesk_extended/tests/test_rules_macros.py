"""Macros: validation, preview, applying one or in bulk, assignment through assign_to, and permissions."""

from unittest.mock import patch

import frappe

from frappe_helpdesk_extended.common import names
from frappe_helpdesk_extended.helpdesk_extended.doctype.hdx_macro.hdx_macro import has_permission
from frappe_helpdesk_extended.rules import macros

from .test_views import make_team, make_user
from .utils import PREFIX, RulesTestCase, action, assignees, make_agent, make_ticket, make_trigger, tags

AGENT = f"{PREFIX}macro.agent@example.com"
AGENT2 = f"{PREFIX}macro.agent2@example.com"
MANAGER = f"{PREFIX}macro.manager@example.com"
TEAM = f"{PREFIX}macro_team"
OTHER_TEAM = f"{PREFIX}macro_other_team"


def act(field, value):
    return {"field": field, "value": value}


def make_macro(actions=(), label="macro", scope="Global", teams=(), **fields):
    return frappe.get_doc(
        {
            "doctype": names.MACRO,
            "title": f"{PREFIX}{label}",
            "available_for": scope,
            "teams": [{"team": t} for t in teams],
            "enabled": 1,
            "actions": list(actions),
            **fields,
        }
    ).insert()


class TestMacroValidation(RulesTestCase):
    def test_needs_an_action_or_a_response(self):
        with self.assertRaises(frappe.ValidationError):
            make_macro()

    def test_sensitive_and_unknown_fields_are_refused(self):
        for field in ("sla", "_assign", names.SOLVED_ON, "customer", "no_such_field"):
            with self.subTest(field=field), self.assertRaises(frappe.ValidationError):
                make_macro([act(field, "x")])

    def test_select_value_must_be_an_option(self):
        with self.assertRaises(frappe.ValidationError):
            make_macro([act("priority", "Nope")])
        self.assertTrue(make_macro([act("priority", "High")]).name)

    def test_duplicate_field_is_refused(self):
        with self.assertRaises(frappe.ValidationError):
            make_macro([act("priority", "High"), act("PRIORITY", "Low")])

    def test_team_scope_needs_a_team(self):
        with self.assertRaises(frappe.ValidationError):
            make_macro([act("priority", "High")], scope="Team")

    def test_empty_response_is_refused(self):
        with self.assertRaises(frappe.ValidationError):
            make_macro(has_response=1, response="<p> </p>")

    # HDX assigns through Helpdesk's assign_to, which takes any number of users.
    def test_assignee_accepts_several_users(self):
        make_agent(AGENT)
        make_agent(AGENT2)
        self.assertTrue(make_macro([act("_assignee", f"{AGENT},{AGENT2}")]).name)

    def test_assignee_accepts_a_json_list(self):
        make_agent(AGENT)
        self.assertTrue(make_macro([act("_assignee", f'["{AGENT}"]')]).name)

    def test_me_sentinel_is_never_validated_at_save(self):
        self.assertTrue(make_macro([act("_assignee", macros.ME_SENTINEL)]).name)

    def test_unknown_assignee_is_refused(self):
        with self.assertRaises(frappe.ValidationError):
            make_macro([act("_assignee", "nobody@example.invalid")])


class TestMacroApply(RulesTestCase):
    def test_fields_tags_and_response(self):
        ticket = make_ticket(priority="Low")
        macro = make_macro(
            [act("priority", "High"), act("_add_tags", "macro-tag")],
            has_response=1,
            response_type="Comment",
            response="<p>Hi {{ ticket.subject }}</p>",
        )
        macros.apply_macro(macro.name, ticket.name)
        self.assertEqual(frappe.db.get_value("HD Ticket", ticket.name, "priority"), "High")
        self.assertIn("macro-tag", tags(ticket.name))
        comment = frappe.get_all("HD Ticket Comment", filters={"reference_ticket": ticket.name}, pluck="content")
        self.assertTrue(any(ticket.subject in c for c in comment))

    def test_tags_survive_a_trigger_fired_by_the_same_macro(self):
        # The macro's tags are written before the ticket save; a trigger the save fires must build on them.
        make_trigger(
            [["Ticket", "priority", "==", "High"]],
            actions=[action("Ticket", "_add_tags", "from-trigger")],
        )
        ticket = make_ticket(priority="Low")
        macro = make_macro([act("priority", "High"), act("_add_tags", "from-macro")])
        macros.apply_macro(macro.name, ticket.name)
        self.assertTrue({"from-macro", "from-trigger"} <= tags(ticket.name))

    def test_assignee_replaces_assignment_through_assign_to(self):
        make_agent(AGENT)
        make_agent(AGENT2)
        ticket = make_ticket()
        macros.apply_macro(make_macro([act("_assignee", AGENT)], label="one").name, ticket.name)
        self.assertEqual(assignees(ticket.name), [AGENT])

        macros.apply_macro(make_macro([act("_assignee", f"{AGENT},{AGENT2}")], label="two").name, ticket.name)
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
        macro = make_macro([act("_assignee", macros.ME_SENTINEL)])
        frappe.set_user(AGENT)
        macros.apply_macro(macro.name, ticket.name)
        frappe.set_user("Administrator")
        self.assertEqual(assignees(ticket.name), [AGENT])

    def test_field_updates_override_the_macro(self):
        ticket = make_ticket(priority="Low")
        macro = make_macro([act("priority", "High")])
        macros.apply_macro(macro.name, ticket.name, field_updates=[act("priority", "Medium")])
        self.assertEqual(frappe.db.get_value("HD Ticket", ticket.name, "priority"), "Medium")

    def test_field_updates_cannot_touch_sensitive_fields(self):
        ticket = make_ticket()
        macro = make_macro([act("priority", "High")])
        with self.assertRaises(frappe.ValidationError):
            macros.apply_macro(macro.name, ticket.name, field_updates=[act("_assign", "[]")])

    def test_closed_ticket_and_disabled_macro_are_refused(self):
        ticket = make_ticket()
        macro = make_macro([act("priority", "High")])
        frappe.db.set_value(names.MACRO, macro.name, "enabled", 0)
        with self.assertRaises(frappe.ValidationError):
            macros.apply_macro(macro.name, ticket.name)
        frappe.db.set_value(names.MACRO, macro.name, "enabled", 1)
        frappe.db.set_value("HD Ticket", ticket.name, "status", "Closed")
        with self.assertRaises(frappe.PermissionError):
            macros.apply_macro(macro.name, ticket.name)

    def test_preview_does_not_write(self):
        ticket = make_ticket(priority="Low")
        macro = make_macro(
            [act("priority", "High"), act("_assignee", macros.ME_SENTINEL)],
            has_response=1,
            response="<p>{{ ticket.priority }}</p>",
        )
        preview = macros.preview_macro(macro.name, ticket.name)
        fields = {f["field"]: f for f in preview["field_updates"]}
        self.assertEqual(fields["priority"]["new_value"], "High")
        self.assertIn("_assignee", fields)
        self.assertIn("High", preview["response"])
        self.assertEqual(frappe.db.get_value("HD Ticket", ticket.name, "priority"), "Low")

    def test_get_macro_actions_reports_the_assignee(self):
        make_agent(AGENT)
        macro = make_macro([act("priority", "High"), act("_assignee", AGENT), act("_add_tags", "x")])
        result = macros.get_macro_actions(macro.name)
        fields = {a["field"]: a for a in result["actions"]}
        self.assertEqual(set(fields), {"priority", "_assignee"})
        self.assertEqual(fields["_assignee"]["value"], AGENT)

    def test_before_apply_hook_and_registered_fields(self):
        ticket = make_ticket()
        entry = {
            "prefix": "_probe__",
            "read_only": ["locked"],
            "apply": "frappe_helpdesk_extended.tests.test_rules_macros.probe_apply",
        }
        with (
            patch("frappe_helpdesk_extended.common.registry.macro_fields", return_value=[entry]),
            patch(
                "frappe.get_hooks",
                side_effect=self.hooks(hdx_macro_before_apply=[f"{__name__}.probe_before"]),
            ),
        ):
            macro = make_macro([act("_probe__colour", "blue")])
            with self.assertRaises(frappe.ValidationError):
                make_macro([act("_probe__locked", "x")], label="locked")
            macros.apply_macro(macro.name, ticket.name)
        self.assertEqual(frappe.flags.hdx_probe_before, (ticket.name, "macro"))
        self.assertEqual(frappe.flags.hdx_probe_apply, (ticket.name, {"colour": "blue"}))

    def hooks(self, **overrides):
        real = frappe.get_hooks

        def get_hooks(hook=None, *args, **kwargs):
            return overrides[hook] if hook in overrides else real(hook, *args, **kwargs)

        return get_hooks

    def test_bulk_chunk_applies_each_ticket_and_reports(self):
        ok, closed = make_ticket("ok", priority="Low"), make_ticket("closed")
        frappe.db.set_value("HD Ticket", closed.name, "status", "Closed")
        macro = make_macro([act("priority", "High")])
        with (
            patch("frappe.db.commit"),
            patch("frappe.publish_realtime") as publish,
        ):
            macros._process_macro_chunk(macro.name, [ok.name, closed.name], user="Administrator", bulk_id="b1")
        self.assertEqual(frappe.db.get_value("HD Ticket", ok.name, "priority"), "High")
        event, payload = publish.call_args.args[:2]
        self.assertEqual(event, "hdx:bulk_macro_chunk_complete")
        self.assertEqual((payload["success_count"], payload["failed_count"]), (1, 1))
        self.assertEqual(payload["failed_ticket_ids"], [closed.name])


def probe_before(ticket, macro=None, field_updates=None, source=None):
    frappe.flags.hdx_probe_before = (ticket.name, source)


def probe_apply(ticket, updates):
    frappe.flags.hdx_probe_apply = (ticket.name, updates)


class TestMacroPermissions(RulesTestCase):
    def setUp(self):
        super().setUp()
        make_user(AGENT, ["Agent"])
        make_user(AGENT2, ["Agent"])
        make_user(MANAGER, ["Agent", "Agent Manager"])
        for user in (AGENT, AGENT2, MANAGER):
            make_agent(user, roles=())
        make_team(TEAM, [AGENT])
        make_team(OTHER_TEAM, [AGENT2])
        self.global_macro = make_macro([act("priority", "High")], label="global")
        self.team_macro = make_macro([act("priority", "High")], label="team", scope="Team", teams=[TEAM])
        frappe.set_user(AGENT2)
        self.personal = make_macro([act("priority", "High")], label="personal", scope="Personal")
        frappe.set_user("Administrator")

    def visible(self, user):
        frappe.set_user(user)
        try:
            return set(frappe.get_list(names.MACRO, filters={"title": ["like", f"{PREFIX}%"]}, pluck="name"))
        finally:
            frappe.set_user("Administrator")

    def test_agents_read_global_their_teams_and_their_own(self):
        self.assertEqual(self.visible(AGENT), {self.global_macro.name, self.team_macro.name})
        self.assertEqual(self.visible(AGENT2), {self.global_macro.name, self.personal.name})
        self.assertEqual(self.visible(MANAGER), {self.global_macro.name, self.team_macro.name, self.personal.name})
        self.assertTrue(has_permission(self.team_macro, "read", AGENT))
        self.assertFalse(has_permission(self.team_macro, "read", AGENT2))
        self.assertFalse(has_permission(self.personal, "read", AGENT))

    def test_only_managers_write_shared_macros(self):
        self.assertFalse(has_permission(self.global_macro, "write", AGENT))
        self.assertFalse(has_permission(self.team_macro, "write", AGENT))
        self.assertTrue(has_permission(self.global_macro, "write", MANAGER))
        self.assertTrue(has_permission(self.personal, "write", AGENT2))
        self.assertTrue(has_permission(self.personal, "delete", AGENT2))

    def test_agents_cannot_create_or_promote_to_a_shared_scope(self):
        frappe.set_user(AGENT)
        with self.assertRaises(frappe.PermissionError):
            make_macro([act("priority", "High")], label="sneaky")
        frappe.set_user(AGENT2)
        self.personal.available_for = "Global"
        with self.assertRaises(frappe.PermissionError):
            self.personal.save()
        frappe.set_user("Administrator")

    def test_making_a_macro_personal_hands_it_to_the_editor(self):
        frappe.set_user(MANAGER)
        macro = frappe.get_doc(names.MACRO, self.global_macro.name)
        macro.available_for = "Personal"
        macro.save()
        frappe.set_user("Administrator")
        self.assertEqual(frappe.db.get_value(names.MACRO, macro.name, "owner"), MANAGER)

    def test_customers_get_nothing(self):
        self.assertFalse(has_permission(self.global_macro, "read", "Guest"))


class TestMacroAllAtOnce(RulesTestCase):
    """A macro's changes and the message go together: one request, one trigger run that sees all of it."""

    def setUp(self):
        super().setUp()
        make_agent(AGENT)
        # No outgoing account on test sites: replies are recorded, not emailed
        frappe.db.set_single_value("HD Settings", "enable_reply_email_via_agent", 0)
        self.ticket = make_ticket()
        self.macro = make_macro(
            [act("priority", "High"), act("_add_tags", "escalated"), act("_assignee", AGENT)],
            label="all at once",
            has_response=1,
            response="<p>Escalated</p>",
        )
        state = [["Ticket", "priority", "==", "High"], ["Ticket", "_tags", "in", "escalated"]]
        state.append(["Ticket", "_assignee", "==", AGENT])
        updated = ["Ticket", "_ticket_event", "is", "updated"]
        make_trigger(
            [updated, ["Ticket", "_communication", "is", "sent"], *state],
            actions=[action("Ticket", "_add_tags", "saw-reply-and-changes")],
            label="reply and changes",
        )
        make_trigger([updated, *state], actions=[action("Ticket", "_add_tags", "saw-changes")], label="changes")
        # Fires once per run, so its notes count the runs
        make_trigger(
            [updated],
            actions=[{"category": "Ticket", "sub_category": "_add_comment", "message": "<p>run marker</p>"}],
            label="count runs",
        )

    def runs(self):
        return frappe.db.count(
            "HD Ticket Comment", {"reference_ticket": self.ticket.name, "content": ["like", "%run marker%"]}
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
        self.assertEqual(self.runs(), 1)

    def test_submit_adds_a_comment_with_the_changes(self):
        macros.submit_ticket_changes(self.ticket.name, macro_name=self.macro.name, comment={"content": "<p>Note</p>"})
        self.assertIn("saw-changes", tags(self.ticket.name))
        self.assertTrue(
            frappe.db.exists("HD Ticket Comment", {"reference_ticket": self.ticket.name, "content": "<p>Note</p>"})
        )
        self.assertEqual(self.runs(), 1)

    def test_a_macro_with_its_response_in_one_request(self):
        macros.apply_macro(self.macro.name, self.ticket.name)
        self.assertTrue({"saw-reply-and-changes", "saw-changes"} <= tags(self.ticket.name))
        self.assertEqual(self.runs(), 1)

    def test_apply_now_sees_the_assignee_and_tags(self):
        macros.apply_macro(self.macro.name, self.ticket.name, response="")
        found = tags(self.ticket.name)
        self.assertIn("saw-changes", found)
        self.assertNotIn("saw-reply-and-changes", found)

    def test_reply_and_comment_together_are_refused(self):
        with self.assertRaises(frappe.ValidationError):
            macros.submit_ticket_changes(
                self.ticket.name, macro_name=self.macro.name, reply={"message": "a"}, comment={"content": "b"}
            )
