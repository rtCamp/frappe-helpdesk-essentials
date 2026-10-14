"""Shared UI endpoints: the permission context, agent search and document history."""

import frappe

from frappe_helpdesk_extended.common import api, names

from .test_views import make_user
from .utils import PREFIX, RulesTestCase, make_agent

AGENT = f"{PREFIX}api.agent@example.com"
MANAGER = f"{PREFIX}api.manager@example.com"


class TestUIContext(RulesTestCase):
    def setUp(self):
        super().setUp()
        make_user(AGENT, ["Agent"])
        make_user(MANAGER, ["Agent", "Agent Manager"])
        make_agent(AGENT, roles=())
        make_agent(MANAGER, roles=())

    def context(self, user):
        frappe.set_user(user)
        try:
            return api.get_ui_context()
        finally:
            frappe.set_user("Administrator")

    def test_agents_read_rules_and_managers_write_them(self):
        agent, manager = self.context(AGENT), self.context(MANAGER)
        self.assertIn(names.TRIGGER, agent["can_read"])
        self.assertNotIn(names.TRIGGER, agent["can_write"])
        self.assertIn(names.MACRO, agent["can_create"])
        self.assertFalse(agent["is_manager"])
        self.assertIn(names.TRIGGER, manager["can_write"])
        self.assertIn(names.SETTINGS, manager["can_write"])
        self.assertTrue(manager["is_manager"])

    def test_feature_switches_come_from_settings(self):
        frappe.db.set_single_value(names.SETTINGS, "automations_enabled", 0)
        frappe.clear_document_cache(names.SETTINGS, names.SETTINGS)
        self.assertFalse(self.context(MANAGER)["automations_enabled"])


class TestAgentsAndHistory(RulesTestCase):
    def test_get_agents_searches_active_agents(self):
        make_agent(AGENT)
        emails = [a["email"] for a in api.get_agents(search="api.agent")]
        self.assertIn(AGENT, emails)
        frappe.db.set_value("HD Agent", AGENT, "is_active", 0)
        self.assertNotIn(AGENT, [a["email"] for a in api.get_agents(search="api.agent")])

    def test_doc_history_lists_field_and_action_changes(self):
        macro = frappe.get_doc(
            {
                "doctype": names.MACRO,
                "title": f"{PREFIX}history",
                "available_for": "Global",
                "actions": [{"field": "priority", "value": "High"}],
            }
        ).insert()
        macro.description = "changed"
        macro.append("actions", {"field": "_add_tags", "value": "x"})
        macro.save(ignore_version=False)  # frappe skips Version records in tests by default
        history = api.get_doc_history(names.MACRO, macro.name)
        contents = " ".join(h["content"] for h in history)
        self.assertIn("changed Description", contents)
        self.assertIn("added action: Add Tags = x", contents)
