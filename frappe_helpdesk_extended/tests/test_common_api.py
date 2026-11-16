"""Shared UI endpoints: the permission context, agent search and document history."""

import frappe

from frappe_helpdesk_extended.common import api, names

from .utils import PREFIX, RulesTestCase, as_user, macro_action, make_agent, make_macro, make_ticket, make_user

AGENT = f"{PREFIX}api.agent@example.com"
MANAGER = f"{PREFIX}api.manager@example.com"
CUSTOMER = f"{PREFIX}api.customer@example.com"


class TestUIContext(RulesTestCase):
    def setUp(self):
        super().setUp()
        make_agent(AGENT)
        make_agent(MANAGER, roles=("Agent", "Agent Manager"))

    def context(self, user):
        with as_user(user):
            return api.get_ui_context()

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
        found = [agent["email"] for agent in api.get_agents(search="api.agent")]
        self.assertIn(AGENT, found)

        frappe.db.set_value("HD Agent", AGENT, "is_active", 0)
        found = [agent["email"] for agent in api.get_agents(search="api.agent")]
        self.assertNotIn(AGENT, found)

    def test_doc_history_lists_field_and_action_changes(self):
        macro = make_macro([macro_action("priority", "High")], label="history")
        macro.description = "changed"
        macro.append("actions", macro_action("_add_tags", "x"))
        # Frappe skips Version records in tests unless asked.
        macro.save(ignore_version=False)

        history = api.get_doc_history(names.MACRO, macro.name)
        contents = " ".join(entry["content"] for entry in history)
        self.assertIn("changed Description", contents)
        self.assertIn("added action: Add Tags = x", contents)

    def test_history_and_meta_are_for_agents_and_the_apps_own_doctypes(self):
        make_agent(AGENT)
        make_user(CUSTOMER, ["HD Customer"], user_type="Website User")
        ticket = make_ticket(raised_by=CUSTOMER)
        for user in (CUSTOMER, AGENT):
            with self.subTest(user=user), as_user(user):
                with self.assertRaises(frappe.PermissionError):
                    api.get_doc_history("HD Ticket", ticket.name)
                with self.assertRaises(frappe.PermissionError):
                    api.get_doc_with_meta("HD Ticket", ticket.name)
        make_agent(MANAGER, roles=("Agent", "Agent Manager"))
        with as_user(MANAGER):
            self.assertIn("tabs", api.get_doc_with_meta(names.SETTINGS))

    def test_history_leaves_out_fields_the_user_cannot_read(self):
        """An Agent Manager cannot read the AI provider settings, so their history is left out too."""
        settings = frappe.get_doc(names.SETTINGS)
        settings.endpoint = "https://internal-gateway.example.invalid/v1"
        settings.extra_headers = "X-Subscription-Key: gateway-secret"
        settings.automations_enabled = 0 if settings.automations_enabled else 1
        settings.save(ignore_version=False)
        make_agent(MANAGER, roles=("Agent", "Agent Manager"))
        with as_user(MANAGER):
            contents = " ".join(entry["content"] for entry in api.get_doc_history(names.SETTINGS, names.SETTINGS))
        self.assertNotIn("internal-gateway", contents)
        self.assertNotIn("gateway-secret", contents)
        self.assertIn("Automations", contents)


class TestSettingsPermissions(RulesTestCase):
    def test_agent_managers_cannot_change_the_ai_provider(self):
        import frappe.client

        make_agent(MANAGER, roles=("Agent", "Agent Manager"))
        frappe.db.set_single_value(
            names.SETTINGS, {"endpoint": "https://llm.example.invalid/v1", "automations_enabled": 1}
        )
        with as_user(MANAGER):
            frappe.client.set_value(
                names.SETTINGS, names.SETTINGS, {"endpoint": "https://elsewhere.example", "automations_enabled": 0}
            )
        self.assertEqual(frappe.db.get_single_value(names.SETTINGS, "endpoint"), "https://llm.example.invalid/v1")
        self.assertEqual(frappe.db.get_single_value(names.SETTINGS, "automations_enabled"), 0)
