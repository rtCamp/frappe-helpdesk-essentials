"""AI triage: off means inert; on, tickets are classified (provider mocked), and rules, macros and views see it."""

import json
from unittest.mock import MagicMock, patch

import frappe
from frappe.utils import add_to_date, now_datetime

from frappe_helpdesk_extended.ai_triage import gate, providers, triage
from frappe_helpdesk_extended.ai_triage import rules as triage_rules
from frappe_helpdesk_extended.ai_triage import views as triage_views
from frappe_helpdesk_extended.ai_triage.api import get_ticket_triage, retriage_ticket
from frappe_helpdesk_extended.ai_triage.macros import get_macro_fields
from frappe_helpdesk_extended.common import names, registry, rules_bridge
from frappe_helpdesk_extended.rules import macros as rule_macros
from frappe_helpdesk_extended.rules.automation import _build_condition

from .test_views import make_user
from .utils import (
    PREFIX,
    RulesTestCase,
    action,
    make_agent,
    make_ticket,
    make_trigger,
    receive_email,
    reset_rule_state,
    tags,
)

AGENT = f"{PREFIX}triage.agent@example.com"
INTENT_TITLE = f"{PREFIX}Billing question"
SUB_INTENT_TITLE = f"{PREFIX}Refund"
SENTIMENT = f"{PREFIX}calm"

AI_ON = {
    "ai_enabled": 1,
    "auto_triage_on_create": 1,
    "require_triage_before_triggers": 0,
    "lock_timeout_minutes": 3,
    "block_macros_while_pending": 0,
    "provider": "OpenAI-compatible",
    "endpoint": "https://llm.example.invalid/v1",
    "model": "test-model",
}


def classification(**overrides):
    data = {
        "intent": INTENT_TITLE,
        "sub_intent": SUB_INTENT_TITLE,
        "sentiment": SENTIMENT,
        "language": "en",
        "priority": "high",
        "summary": "Customer asks about a refund",
        "confidence": {"intent": 0.9, "sentiment": 0.8, "language": 0.99},
    }
    data.update(overrides)
    return providers.ProviderResult(
        classification=data, model="test-model", tokens_in=10, tokens_out=5, raw={"id": "x"}
    )


def clear_ai_caches():
    frappe.clear_document_cache(names.SETTINGS, names.SETTINGS)
    triage.clear_catalogue_cache()
    registry.clear_rule_registry()


class TriageTestCase(RulesTestCase):
    """AI settings and the triage catalogue live in caches the savepoint rollback does not reach."""

    def setUp(self):
        super().setUp()
        # Jobs are never queued in tests; the job function is called directly where it matters.
        enqueue = patch("frappe.enqueue")
        self.enqueue = enqueue.start()
        self.addCleanup(enqueue.stop)
        # The triage job commits; that would end the test's savepoint.
        commit = patch("frappe.db.commit")
        commit.start()
        self.addCleanup(commit.stop)
        # Start from AI triage off, whatever the site has (restored by the rollback).
        frappe.db.set_single_value(names.SETTINGS, "ai_enabled", 0)
        self.intent = frappe.get_doc(
            {"doctype": names.TRIAGE_INTENT, "title": INTENT_TITLE, "name": "billing_key"}
        ).insert(set_name="billing_key")
        self.sub_intent = frappe.get_doc({"doctype": names.TRIAGE_SUB_INTENT, "title": SUB_INTENT_TITLE}).insert()
        frappe.get_doc({"doctype": names.TRIAGE_SENTIMENT, "name": SENTIMENT, "icon": "🙂"}).insert(set_name=SENTIMENT)
        clear_ai_caches()

    def tearDown(self):
        super().tearDown()
        clear_ai_caches()

    def ai(self, **overrides):
        frappe.db.set_single_value(names.SETTINGS, {**AI_ON, **overrides})
        clear_ai_caches()

    def triage_row(self, ticket):
        return frappe.db.get_value(names.TICKET_TRIAGE, {"ticket": ticket.name}, "*", as_dict=True)

    def run_job(self, ticket, result=None):
        provider = MagicMock()
        provider.classify.return_value = result or classification()
        with (
            patch("frappe_helpdesk_extended.ai_triage.triage.get_provider", return_value=provider),
            patch("frappe.db.rollback"),
        ):
            reset_rule_state()
            triage.run_triage(ticket.name)
        return provider


class TestAIOff(TriageTestCase):
    def test_nothing_registers(self):
        self.assertEqual(triage_rules.get_conditions(), [])
        self.assertEqual(triage_rules.get_actions(), [])
        self.assertEqual(get_macro_fields(), [])
        self.assertEqual(triage_views.filterable_fields("HD Ticket"), [])
        self.assertEqual(triage_views.filter_resolvers("HD Ticket"), [])
        self.assertFalse(gate.defer_created_pass(None))
        self.assertIsNone(registry.rule_condition("AI Triage"))

    def test_no_row_no_job_no_call(self):
        with patch("frappe_helpdesk_extended.ai_triage.providers.requests.post") as post:
            ticket = make_ticket()
            triage.run_triage(ticket.name)
        self.assertIsNone(self.triage_row(ticket))
        self.enqueue.assert_not_called()
        post.assert_not_called()

    def test_retriage_is_refused(self):
        ticket = make_ticket()
        with self.assertRaises(frappe.ValidationError):
            retriage_ticket(ticket.name)


class TestClassification(TriageTestCase):
    def test_new_ticket_gets_a_pending_row_and_one_job(self):
        self.ai()
        ticket = make_ticket()
        self.assertEqual(self.triage_row(ticket).status, "Pending")
        self.enqueue.assert_called_once()
        kwargs = self.enqueue.call_args.kwargs
        self.assertEqual(kwargs["queue"], "long")
        self.assertTrue(kwargs["deduplicate"])
        self.assertIn(ticket.name, kwargs["job_id"])

    def test_no_job_when_auto_triage_is_off(self):
        self.ai(auto_triage_on_create=0)
        ticket = make_ticket()
        self.assertIsNone(self.triage_row(ticket))
        self.enqueue.assert_not_called()

    def test_job_records_the_classification_with_names_from_titles(self):
        self.ai()
        ticket = make_ticket()
        provider = self.run_job(ticket)
        row = self.triage_row(ticket)
        self.assertEqual(row.status, "Completed")
        self.assertEqual(row.intent, "billing_key")  # the model answered with the title
        self.assertEqual(row.sub_intent, self.sub_intent.name)
        self.assertEqual(row.sentiment, SENTIMENT)
        self.assertEqual(row.language, "English")
        self.assertEqual((row.tokens_in, row.tokens_out, row.model), (10, 5, "test-model"))
        _prompt, text, schema = provider.classify.call_args.args
        self.assertIn(ticket.subject, text)
        self.assertIn(INTENT_TITLE, schema["properties"]["intent"]["enum"])

    def test_unknown_values_are_dropped(self):
        self.ai()
        ticket = make_ticket()
        self.run_job(ticket, classification(intent="Made up", sub_intent=None, sentiment="weird"))
        row = self.triage_row(ticket)
        self.assertEqual(row.status, "Completed")
        self.assertIsNone(row.intent)
        self.assertIsNone(row.sub_intent)
        self.assertIsNone(row.sentiment)

    def test_no_sub_reason_means_no_sub_intent(self):
        self.ai()
        ticket = make_ticket()
        self.run_job(ticket, classification(sub_intent=triage.NO_SUB_INTENT))
        row = self.triage_row(ticket)
        self.assertEqual(row.intent, self.intent.name)
        self.assertIsNone(row.sub_intent)

    def test_provider_error_records_failed(self):
        self.ai()
        ticket = make_ticket()
        provider = MagicMock()
        provider.classify.side_effect = RuntimeError("boom")
        with (
            patch("frappe_helpdesk_extended.ai_triage.triage.get_provider", return_value=provider),
            patch("frappe.db.rollback"),
        ):
            triage.run_triage(ticket.name)
        row = self.triage_row(ticket)
        self.assertEqual(row.status, "Failed")
        self.assertIn("boom", row.error)

    def test_no_intents_fails_without_a_call(self):
        self.ai()
        ticket = make_ticket()
        frappe.db.set_value(names.TRIAGE_INTENT, {"name": ["is", "set"]}, "enabled", 0)
        clear_ai_caches()
        provider = self.run_job(ticket)
        provider.classify.assert_not_called()
        self.assertEqual(self.triage_row(ticket).error, "No active intents configured")

    def test_api_returns_titles_and_icon(self):
        self.ai()
        ticket = make_ticket()
        self.run_job(ticket)
        data = get_ticket_triage(ticket.name)
        self.assertEqual(data["intent_title"], INTENT_TITLE)
        self.assertEqual(data["sentiment_icon"], "🙂")
        self.assertEqual(data["awaiting_created_triggers"], 0)

    def test_retriage_resets_and_queues(self):
        self.ai()
        ticket = make_ticket()
        self.run_job(ticket)
        self.enqueue.reset_mock()
        retriage_ticket(ticket.name)
        self.assertEqual(self.triage_row(ticket).status, "Pending")
        self.enqueue.assert_called_once()

    def test_intent_options_show_titles_and_store_names(self):
        from frappe_helpdesk_extended.ai_triage.api import get_intent_options

        self.assertIn({"label": INTENT_TITLE, "value": "billing_key"}, get_intent_options())

    def test_ticket_delete_removes_the_row(self):
        self.ai()
        ticket = make_ticket()
        frappe.delete_doc("HD Ticket", ticket.name, force=True, ignore_permissions=True)
        self.assertFalse(frappe.db.exists(names.TICKET_TRIAGE, {"ticket": ticket.name}))


class TestSchema(TriageTestCase):
    def test_sub_intent_included_when_list_non_empty(self):
        schema = triage.build_triage_schema(["a"], ["b"], ["c"])
        self.assertIn("sub_intent", schema["properties"])
        self.assertIn("sub_intent", schema["required"])
        self.assertEqual(schema["properties"]["sub_intent"]["enum"], ["b", triage.NO_SUB_INTENT])

    def test_schema_has_no_null_in_enums_or_types(self):
        """Portable across providers: Gemini, for one, documents enums as strings only."""

        def walk(node):
            if isinstance(node, dict):
                self.assertNotIn(None, node.get("enum", []))
                self.assertNotIn("null", node.get("type") if isinstance(node.get("type"), list) else [])
                for value in node.values():
                    walk(value)

        walk(triage.build_triage_schema(["a"], ["b"], ["c"]))

    def test_sub_intent_omitted_when_list_empty(self):
        schema = triage.build_triage_schema(["a"], [], ["c"])
        self.assertNotIn("sub_intent", schema["properties"])
        self.assertNotIn("sub_intent", schema["required"])


class TestProviders(TriageTestCase):
    def settings(self, **overrides):
        self.ai(**overrides)
        return frappe.get_cached_doc(names.SETTINGS)

    def failure(self, status, text="", retry_after=None):
        reply = MagicMock(status_code=status, ok=False, text=text)
        reply.headers = {"Retry-After": retry_after} if retry_after else {}
        return reply

    def response(self):
        reply = MagicMock()
        reply.json.return_value = {
            "model": "m",
            "usage": {"prompt_tokens": 3, "completion_tokens": 4},
            "choices": [{"message": {"content": json.dumps({"intent": "x"})}}],
        }
        return reply

    def test_openai_compatible_request(self):
        provider = providers.get_provider(self.settings())
        with patch("frappe_helpdesk_extended.ai_triage.providers.requests.post", return_value=self.response()) as post:
            result = provider.classify("prompt", "text", {"type": "object"})
        url = post.call_args.args[0]
        body = post.call_args.kwargs["json"]
        self.assertEqual(url, "https://llm.example.invalid/v1/chat/completions")
        self.assertEqual(body["model"], "test-model")
        self.assertTrue(body["response_format"]["json_schema"]["strict"])
        self.assertEqual(result.classification, {"intent": "x"})
        self.assertEqual((result.tokens_in, result.tokens_out), (3, 4))

    def test_azure_request(self):
        provider = providers.get_provider(self.settings(provider="Azure OpenAI", api_version="2024-12-01-preview"))
        with patch("frappe_helpdesk_extended.ai_triage.providers.requests.post", return_value=self.response()) as post:
            provider.classify("prompt", "text", {"type": "object"})
        self.assertEqual(
            post.call_args.args[0],
            "https://llm.example.invalid/v1/openai/deployments/test-model/chat/completions"
            "?api-version=2024-12-01-preview",
        )
        self.assertIn("api-key", post.call_args.kwargs["headers"])
        self.assertNotIn("model", post.call_args.kwargs["json"])

    def with_key(self, key="secret-key"):
        from frappe.utils.password import set_encrypted_password

        set_encrypted_password(names.SETTINGS, names.SETTINGS, key, "api_key")

    def headers_sent(self, **overrides):
        provider = providers.get_provider(self.settings(**overrides))
        with patch("frappe_helpdesk_extended.ai_triage.providers.requests.post", return_value=self.response()) as post:
            provider.classify("prompt", "text", {"type": "object"})
        return post.call_args.kwargs

    def test_extra_headers_and_the_key_placeholder(self):
        self.with_key()
        sent = self.headers_sent(extra_headers="X-Team: support\n\n# a comment\n")
        self.assertEqual(sent["headers"]["X-Team"], "support")
        self.assertEqual(sent["headers"]["Authorization"], "Bearer secret-key")

        # A header that carries the key replaces the default auth header
        sent = self.headers_sent(extra_headers="Ocp-Apim-Subscription-Key: {api_key}")
        self.assertEqual(sent["headers"]["Ocp-Apim-Subscription-Key"], "secret-key")
        self.assertNotIn("Authorization", sent["headers"])
        sent = self.headers_sent(provider="Azure OpenAI", extra_headers="Ocp-Apim-Subscription-Key: {api_key}")
        self.assertNotIn("api-key", sent["headers"])

    def test_a_malformed_header_line_is_refused(self):
        with self.assertRaises(ValueError):
            providers.get_provider(self.settings(extra_headers="no colon here"))

    def test_the_timeout_setting_is_used(self):
        self.assertEqual(self.headers_sent(request_timeout=7)["timeout"], 7)
        self.assertEqual(self.headers_sent(request_timeout=0)["timeout"], providers.TIMEOUT_SECONDS)

    def test_one_retry_on_busy_or_server_errors_and_timeouts(self):
        provider = providers.get_provider(self.settings())
        target = "frappe_helpdesk_extended.ai_triage.providers.requests.post"
        with patch("frappe_helpdesk_extended.ai_triage.providers.time.sleep") as sleep:
            with patch(target, side_effect=[self.failure(503), self.response()]) as post:
                self.assertEqual(provider.classify("p", "t", {}).classification, {"intent": "x"})
            self.assertEqual(post.call_count, 2)
            with patch(target, side_effect=[self.failure(429, retry_after="60"), self.response()]):
                provider.classify("p", "t", {})
            sleep.assert_called_with(providers.MAX_RETRY_WAIT_SECONDS)
            with patch(target, side_effect=[providers.requests.Timeout(), self.response()]) as post:
                provider.classify("p", "t", {})
            self.assertEqual(post.call_count, 2)
            with patch(target, side_effect=[self.failure(503), self.failure(503)]) as post:
                with self.assertRaises(providers.requests.HTTPError):
                    provider.classify("p", "t", {})
            self.assertEqual(post.call_count, 2)

    def test_no_retry_on_a_rejected_request_and_the_reason_is_kept(self):
        provider = providers.get_provider(self.settings())
        failure = self.failure(400, text='{"error": "Invalid JSON payload: unknown field"}')
        with patch("frappe_helpdesk_extended.ai_triage.providers.requests.post", side_effect=[failure]) as post:
            with self.assertRaises(providers.requests.HTTPError) as caught:
                provider.classify("p", "t", {})
        self.assertEqual(post.call_count, 1)
        self.assertIn("unknown field", str(caught.exception))


class TestHeldCreatedPass(TriageTestCase):
    def setUp(self):
        super().setUp()
        self.ai(require_triage_before_triggers=1)
        make_trigger(
            [
                ["Ticket", "_ticket_event", "is", "created"],
                ["AI Triage", "intent", "==", "billing_key"],
            ],
            actions=[action("Ticket", "_add_tags", "billing-by-ai")],
        )

    def test_created_pass_waits_for_triage_then_sees_it(self):
        ticket = make_ticket()
        self.assertTrue(rules_bridge.is_created_pass_pending(ticket.name))
        self.assertNotIn("billing-by-ai", tags(ticket.name))
        self.run_job(ticket)
        self.assertFalse(rules_bridge.is_created_pass_pending(ticket.name))
        self.assertIn("billing-by-ai", tags(ticket.name))

    def test_late_triage_releases_without_running(self):
        ticket = make_ticket()
        frappe.db.set_value("HD Ticket", ticket.name, "creation", add_to_date(now_datetime(), minutes=-10))
        self.run_job(ticket)
        self.assertFalse(rules_bridge.is_created_pass_pending(ticket.name))
        self.assertNotIn("billing-by-ai", tags(ticket.name))

    def test_sweep_releases_passes_past_the_timeout(self):
        late, fresh = make_ticket("late"), make_ticket("fresh")
        frappe.db.set_value("HD Ticket", late.name, "creation", add_to_date(now_datetime(), minutes=-10))
        gate.release_expired_passes()
        self.assertFalse(rules_bridge.is_created_pass_pending(late.name))
        self.assertTrue(rules_bridge.is_created_pass_pending(fresh.name))
        self.assertNotIn("billing-by-ai", tags(late.name))


class TestFreeze(TriageTestCase):
    def setUp(self):
        super().setUp()
        self.ai(require_triage_before_triggers=1)
        make_user(AGENT, ["Agent"])
        make_agent(AGENT, roles=())
        self.ticket = make_ticket()
        reset_rule_state()

    def as_agent(self, fn):
        frappe.set_user(AGENT)
        try:
            return fn()
        finally:
            frappe.set_user("Administrator")

    def save(self):
        doc = frappe.get_doc("HD Ticket", self.ticket.name)
        doc.priority = "High"
        doc.save(ignore_permissions=True)

    def comment(self):
        frappe.get_doc(
            {"doctype": "HD Ticket Comment", "reference_ticket": self.ticket.name, "content": "<p>x</p>"}
        ).insert(ignore_permissions=True)

    def test_agent_writes_wait_for_triage(self):
        for fn in (self.save, self.comment):
            with self.subTest(fn=fn.__name__), self.assertRaises(frappe.ValidationError):
                self.as_agent(fn)

    def test_freeze_lifts_after_the_timeout(self):
        frappe.db.set_value("HD Ticket", self.ticket.name, "creation", add_to_date(now_datetime(), minutes=-10))
        self.as_agent(self.save)

    def test_customer_replies_are_not_frozen(self):
        receive_email(self.ticket)

    def test_rule_writes_are_not_frozen(self):
        frappe.flags.hdx_in_rules = True
        try:
            self.as_agent(self.save)
        finally:
            frappe.flags.hdx_in_rules = False

    def test_macros_wait_too(self):
        macro = frappe.get_doc(
            {
                "doctype": names.MACRO,
                "title": f"{PREFIX}freeze",
                "available_for": "Global",
                "enabled": 1,
                "actions": [{"field": "priority", "value": "High"}],
            }
        ).insert()
        with self.assertRaises(frappe.ValidationError):
            self.as_agent(lambda: rule_macros.apply_macro(macro.name, self.ticket.name))


class TestRulesMacrosViews(TriageTestCase):
    def setUp(self):
        super().setUp()
        self.ai()
        self.ticket = make_ticket()
        self.run_job(self.ticket)
        reset_rule_state()

    def test_condition_is_registered_and_evaluates(self):
        self.assertIsNotNone(registry.rule_condition("AI Triage"))
        ctx = frappe._dict()
        self.assertTrue(triage_rules.evaluate(self.ticket, "intent", "==", "billing_key", ctx))
        self.assertFalse(triage_rules.evaluate(self.ticket, "intent", "==", "other", ctx))
        self.assertTrue(triage_rules.evaluate(self.ticket, "confidence_intent", ">", "0.5", ctx))
        self.assertFalse(triage_rules.evaluate(make_ticket("untriaged"), "intent", "==", "billing_key", ctx))

    def test_trigger_on_triage_change_runs_updated_pass(self):
        make_trigger(
            [["AI Triage", "sentiment", "==", SENTIMENT], ["Ticket", "_ticket_event", "is", "updated"]],
            actions=[action("Ticket", "_add_tags", "calm-customer")],
        )
        row = frappe.get_doc(names.TICKET_TRIAGE, {"ticket": self.ticket.name})
        row.summary = "edited"
        row.save()
        self.assertIn("calm-customer", tags(self.ticket.name))

    def test_automation_sql_pushdown(self):
        Ticket = frappe.qb.DocType("HD Ticket")
        criterion = _build_condition(["AI Triage", "intent", "==", "billing_key"], Ticket)
        self.assertIsNotNone(criterion)
        hits = frappe.qb.from_(Ticket).select(Ticket.name).where(criterion).run(pluck=True)
        self.assertIn(self.ticket.name, hits)

    def test_action_sets_a_triage_field_but_not_protected_ones(self):
        triage_rules.apply_action(self.ticket, {"sub_category": "priority", "value": "urgent"}, frappe._dict())
        triage_rules.apply_action(self.ticket, {"sub_category": "status", "value": "Failed"}, frappe._dict())
        row = self.triage_row(self.ticket)
        self.assertEqual((row.priority, row.status), ("urgent", "Completed"))

    def test_macro_sets_triage_fields(self):
        macro = frappe.get_doc(
            {
                "doctype": names.MACRO,
                "title": f"{PREFIX}triage macro",
                "available_for": "Global",
                "enabled": 1,
                "actions": [{"field": "_triage__language", "value": "German"}],
            }
        ).insert()
        rule_macros.apply_macro(macro.name, self.ticket.name)
        self.assertEqual(self.triage_row(self.ticket).language, "German")
        with self.assertRaises(frappe.ValidationError):
            frappe.get_doc(
                {
                    "doctype": names.MACRO,
                    "title": f"{PREFIX}bad",
                    "available_for": "Global",
                    "actions": [{"field": "_triage__status", "value": "Failed"}],
                }
            ).insert()

    def test_block_macros_while_retriage_is_pending(self):
        self.ai(block_macros_while_pending=1)
        frappe.db.set_value(names.TICKET_TRIAGE, {"ticket": self.ticket.name}, "status", "Pending")
        macro = frappe.get_doc(
            {
                "doctype": names.MACRO,
                "title": f"{PREFIX}blocked",
                "available_for": "Global",
                "enabled": 1,
                "actions": [{"field": "priority", "value": "High"}],
            }
        ).insert()
        with self.assertRaises(frappe.ValidationError):
            rule_macros.apply_macro(macro.name, self.ticket.name)

    def test_view_filter_on_triage_fields(self):
        from frappe_helpdesk_extended.views.overrides import get_filterable_fields

        keys = {f["fieldname"] for f in get_filterable_fields("HD Ticket")}
        self.assertIn("_triage__intent", keys)
        self.assertIn("_triage__status", keys)
        other = make_ticket("other")
        resolved = registry.resolve_view_filters("HD Ticket", {"_triage__intent": "billing_key"})
        hits = frappe.get_all("HD Ticket", filters=resolved, pluck="name")
        self.assertIn(self.ticket.name, hits)
        self.assertNotIn(other.name, hits)


class TestTriagePermissions(TriageTestCase):
    def test_customers_get_nothing(self):
        from frappe_helpdesk_extended.ai_triage.permissions import has_permission, permission_query

        self.ai()
        ticket = make_ticket()
        row = frappe.get_doc(names.TICKET_TRIAGE, {"ticket": ticket.name})
        self.assertEqual(permission_query("Guest"), "1=0")
        self.assertFalse(has_permission(row, "read", "Guest"))
        self.assertTrue(has_permission(row, "read", "Administrator"))
