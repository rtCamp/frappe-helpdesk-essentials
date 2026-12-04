"""Tags written by rules, macros and the tag helpers keep `_user_tags` and `Tag Link` rows in step."""

from unittest.mock import patch

import frappe

from frappe_helpdesk_essentials.rules import macros, tags
from frappe_helpdesk_essentials.rules.triggers import process_triggers

from .utils import RulesTestCase, action, macro_action, make_macro, make_ticket, make_trigger, reset_rule_state
from .utils import tags as user_tags


def tag_links(ticket_name) -> set[str]:
    return set(
        frappe.get_all("Tag Link", filters={"document_type": "HD Ticket", "document_name": ticket_name}, pluck="tag")
    )


class TestTagLinks(RulesTestCase):
    # Helpdesk tags a requester's first ticket "First Ticket" in both places itself,
    # so these checks compare the two sets instead of assuming a ticket starts untagged.
    def assertInStep(self, ticket_name):
        self.assertEqual(tag_links(ticket_name), user_tags(ticket_name))

    def test_helpers_write_and_remove_tag_links(self):
        ticket = make_ticket()
        tags.add_tags("HD Ticket", ticket.name, "alpha,beta", _skip_triggers=True)
        self.assertTrue({"alpha", "beta"} <= tag_links(ticket.name))
        self.assertInStep(ticket.name)

        tags.remove_tags("HD Ticket", ticket.name, "ALPHA", _skip_triggers=True)
        self.assertNotIn("alpha", tag_links(ticket.name))
        self.assertInStep(ticket.name)

        tags.set_tags("HD Ticket", ticket.name, "gamma", _skip_triggers=True)
        self.assertEqual(tag_links(ticket.name), {"gamma"})
        self.assertInStep(ticket.name)

    def test_tag_link_title_is_the_ticket_subject(self):
        ticket = make_ticket("titled")
        tags.add_tags("HD Ticket", ticket.name, "titled-tag", _skip_triggers=True)
        self.assertEqual(
            frappe.db.get_value("Tag Link", {"document_name": ticket.name, "tag": "titled-tag"}, "title"),
            ticket.subject,
        )

    def test_rule_actions_sync_tag_links(self):
        ticket = make_ticket()
        tags.add_tags("HD Ticket", ticket.name, "keep,drop", _skip_triggers=True)
        make_trigger(
            [["Ticket", "_ticket_event", "is", "updated"]],
            actions=[action("Ticket", "_add_tags", "new"), action("Ticket", "_remove_tags", "drop")],
        )
        process_triggers(frappe.get_doc("HD Ticket", ticket.name), event="updated")
        self.assertTrue({"keep", "new"} <= user_tags(ticket.name))
        self.assertNotIn("drop", user_tags(ticket.name))
        self.assertInStep(ticket.name)

    def test_set_tags_rule_action_syncs_tag_links(self):
        ticket = make_ticket()
        tags.add_tags("HD Ticket", ticket.name, "keep,drop", _skip_triggers=True)
        make_trigger(
            [["Ticket", "_ticket_event", "is", "updated"]],
            actions=[action("Ticket", "_set_tags", "fresh")],
        )
        process_triggers(frappe.get_doc("HD Ticket", ticket.name), event="updated")
        self.assertEqual(user_tags(ticket.name), {"fresh"})
        self.assertInStep(ticket.name)

    def test_macro_tag_actions_sync_tag_links(self):
        ticket = make_ticket()
        macro = make_macro([macro_action("_add_tags", "from-macro")], label="tagger")
        macros.submit_ticket_changes(ticket.name, macro_name=macro.name)
        self.assertIn("from-macro", tag_links(ticket.name))
        self.assertInStep(ticket.name)

    def test_synced_rows_start_no_trigger_run_of_their_own(self):
        ticket = make_ticket()
        with patch("frappe_helpdesk_essentials.rules.triggers.process_triggers") as process_triggers_mock:
            tags.add_tags("HD Ticket", ticket.name, "quiet", _skip_triggers=True)
        process_triggers_mock.assert_not_called()
        self.assertIn("quiet", tag_links(ticket.name))

    def test_unchanged_tags_write_nothing(self):
        ticket = make_ticket()
        tags.add_tags("HD Ticket", ticket.name, "same", _skip_triggers=True)
        with patch.object(frappe.db, "delete") as delete, patch("frappe.get_doc") as get_doc:
            self.assertFalse(tags.apply_tag_changes("HD Ticket", ticket.name, add=["same"]))
        delete.assert_not_called()
        get_doc.assert_not_called()

    def test_a_rule_keeps_tags_written_after_the_ticket_was_loaded(self):
        """A rule's tag action writes only its own change, not the tag list of the ticket it loaded."""
        make_trigger([["Ticket", "_ticket_event", "is", "updated"]], actions=[action("Ticket", "_add_tags", "new")])
        ticket = make_ticket()
        loaded = frappe.get_doc("HD Ticket", ticket.name)
        tags.add_tags("HD Ticket", ticket.name, "theirs", _skip_triggers=True)
        process_triggers(loaded, event="updated")
        self.assertTrue({"theirs", "new"} <= user_tags(ticket.name))
        self.assertInStep(ticket.name)

    def test_tags_differing_only_by_case_are_one_tag(self):
        ticket = make_ticket()
        tags.add_tags("HD Ticket", ticket.name, "vip", _skip_triggers=True)
        make_trigger([["Ticket", "_ticket_event", "is", "updated"]], actions=[action("Ticket", "_add_tags", "VIP")])
        for _ in range(2):
            process_triggers(frappe.get_doc("HD Ticket", ticket.name), event="updated")
            reset_rule_state()
        self.assertEqual({t for t in user_tags(ticket.name) if t.lower() == "vip"}, {"vip"})
        self.assertEqual(
            frappe.db.count("Tag Link", {"document_type": "HD Ticket", "document_name": ticket.name, "tag": "vip"}),
            1,
        )
        self.assertInStep(ticket.name)
