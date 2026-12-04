"""AI triage: nothing is triaged while it is off; when on, tickets get AI fields (provider mocked) that rules,
macros and views use like any field and customers can neither read nor write."""

import json
from unittest.mock import MagicMock, patch

import frappe
import frappe.client
from frappe.utils import add_to_date, now_datetime
from frappe.utils.password import set_encrypted_password
from helpdesk.api.doc import get_filterable_fields
from helpdesk.helpdesk.doctype.hd_ticket.api import get_one

from frappe_helpdesk_essentials.ai_triage import gate, providers, triage
from frappe_helpdesk_essentials.ai_triage.api import (
    get_intent_options,
    get_sub_intent_options,
    get_ticket_triage,
    retriage_ticket,
)
from frappe_helpdesk_essentials.ai_triage.permissions import has_permission, permission_query
from frappe_helpdesk_essentials.common import names, rules_bridge
from frappe_helpdesk_essentials.rules import macros as rule_macros
from frappe_helpdesk_essentials.rules.automation import _build_condition
from frappe_helpdesk_essentials.rules.triggers import process_triggers

from .utils import (
    PREFIX,
    RulesTestCase,
    action,
    add_tag,
    as_user,
    macro_action,
    make_agent,
    make_macro,
    make_team,
    make_ticket,
    make_trigger,
    make_user,
    note_filters,
    receive_email,
    reset_rule_state,
    tags,
)

AGENT = f"{PREFIX}triage.agent@example.com"
CUSTOMER = "hdx.triage.customer@example.com"
INTENT_TITLE = f"{PREFIX}Billing question"
SUB_INTENT_TITLE = f"{PREFIX}Refund"
SENTIMENT = f"{PREFIX}calm"
SUMMARY = "Customer asks about a refund"
ON_UPDATED = ["Ticket", "_ticket_event", "is", "updated"]
GET_PROVIDER = "frappe_helpdesk_essentials.ai_triage.triage.get_provider"
REQUESTS_POST = "frappe_helpdesk_essentials.ai_triage.providers.requests.post"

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
        "summary": SUMMARY,
        "confidence": {"intent": 0.9, "sentiment": 0.8, "language": 0.99},
        **overrides,
    }
    return providers.ProviderResult(
        classification=data, model="test-model", tokens_in=10, tokens_out=5, raw={"id": "x"}
    )


def clear_ai_caches():
    frappe.clear_document_cache(names.SETTINGS, names.SETTINGS)
    triage.clear_catalogue_cache()


def skipped_pass_logs(ticket):
    # Error Logs outlive the test's rollback and ticket names are reused, so tests compare counts.
    return frappe.db.count(
        "Error Log",
        {"method": triage.DROPPED_PASS_TITLE, "reference_doctype": "HD Ticket", "reference_name": str(ticket.name)},
    )


def created_minutes_ago(ticket, minutes):
    frappe.db.set_value("HD Ticket", ticket.name, "creation", add_to_date(now_datetime(), minutes=-minutes))


class TriageTestCase(RulesTestCase):
    """Clears the AI settings and catalogue caches, which the savepoint rollback does not reach."""

    def setUp(self):
        super().setUp()
        # Jobs are never queued in tests; tests call the job function directly.
        enqueue = patch("frappe.enqueue")
        self.enqueue = enqueue.start()
        self.addCleanup(enqueue.stop)
        # The triage job commits, which would end the test's savepoint.
        commit = patch("frappe.db.commit")
        commit.start()
        self.addCleanup(commit.stop)
        # Start with AI triage off; the rollback restores the site's value.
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

    def enable_ai(self, **overrides):
        frappe.db.set_single_value(names.SETTINGS, {**AI_ON, **overrides})
        clear_ai_caches()

    def triage_values(self, ticket):
        """The ticket's AI fields keyed by the model's names, plus the latest log's error, model and tokens.

        Returns None if the ticket was never triaged.
        """
        fields = names.TRIAGE_TICKET_FIELDS
        row = frappe.db.get_value("HD Ticket", ticket.name, list(fields.values()), as_dict=True)
        if not row or not row[names.TRIAGE_STATUS]:
            return None
        values = frappe._dict({key: row[fieldname] for key, fieldname in fields.items()})
        latest_log = frappe.db.get_value(
            names.TRIAGE_LOG,
            {"ticket": ticket.name},
            ["error", "model", "tokens_in", "tokens_out"],
            as_dict=True,
            order_by="creation desc",
        )
        values.update(latest_log or {})
        return values

    def run_job(self, ticket, result=None, error=None):
        """Run the triage job as a new request, with a provider that returns `result` or raises `error`."""
        provider = MagicMock()
        provider.redact.side_effect = lambda text: text
        if error:
            provider.classify.side_effect = error
        else:
            provider.classify.return_value = result or classification()
        with patch(GET_PROVIDER, return_value=provider), patch("frappe.db.rollback"):
            reset_rule_state()
            triage.run_triage(ticket.name)
        return provider


class TestAIOff(TriageTestCase):
    def test_created_pass_is_not_held(self):
        self.assertFalse(gate.defer_created_pass(None))

    def test_no_status_no_job_no_call(self):
        with patch(REQUESTS_POST) as post:
            ticket = make_ticket()
            triage.run_triage(ticket.name)
        self.assertIsNone(self.triage_values(ticket))
        self.enqueue.assert_not_called()
        post.assert_not_called()

    def test_retriage_is_refused(self):
        ticket = make_ticket()
        with self.assertRaises(frappe.ValidationError):
            retriage_ticket(ticket.name)


class TestClassification(TriageTestCase):
    def test_new_ticket_is_marked_pending_and_gets_one_job(self):
        self.enable_ai()
        ticket = make_ticket()
        self.assertEqual(self.triage_values(ticket).status, "Pending")
        self.enqueue.assert_called_once()
        enqueue_kwargs = self.enqueue.call_args.kwargs
        self.assertEqual(enqueue_kwargs["queue"], "long")
        self.assertTrue(enqueue_kwargs["deduplicate"])
        self.assertIn(ticket.name, enqueue_kwargs["job_id"])

    def test_no_job_when_auto_triage_is_off(self):
        self.enable_ai(auto_triage_on_create=0)
        ticket = make_ticket()
        self.assertIsNone(self.triage_values(ticket))
        self.enqueue.assert_not_called()

    def test_job_records_the_classification_with_names_from_titles(self):
        self.enable_ai()
        ticket = make_ticket()
        provider = self.run_job(ticket)
        values = self.triage_values(ticket)
        self.assertEqual(values.status, "Completed")
        # The provider answered with the intent's title; the ticket stores its name.
        self.assertEqual(values.intent, "billing_key")
        self.assertEqual(values.sub_intent, self.sub_intent.name)
        self.assertEqual(values.sentiment, SENTIMENT)
        self.assertEqual(values.language, "English")
        self.assertEqual((values.tokens_in, values.tokens_out, values.model), (10, 5, "test-model"))
        _prompt, text, schema = provider.classify.call_args.args
        self.assertIn(ticket.subject, text)
        self.assertIn(INTENT_TITLE, schema["properties"]["intent"]["enum"])

    def test_unknown_values_are_dropped(self):
        self.enable_ai()
        ticket = make_ticket()
        self.run_job(ticket, classification(intent="Made up", sub_intent=None, sentiment="weird"))
        values = self.triage_values(ticket)
        self.assertEqual(values.status, "Completed")
        self.assertIsNone(values.intent)
        self.assertIsNone(values.sub_intent)
        self.assertIsNone(values.sentiment)

    def test_odd_values_are_cleaned_instead_of_failing_the_triage(self):
        self.enable_ai()
        ticket = make_ticket()
        self.run_job(
            ticket,
            classification(
                intent=INTENT_TITLE.upper(),
                priority="Critical",
                language="x" * 500,
                summary="y" * 5000,
                confidence={"intent": 7, "sentiment": "high", "language": 0.5},
            ),
        )
        values = self.triage_values(ticket)
        self.assertEqual(values.status, "Completed")
        self.assertEqual(values.intent, self.intent.name)
        self.assertFalse(values.priority)
        self.assertLessEqual(len(values.language), triage.LANGUAGE_LIMIT)
        self.assertEqual(len(values.summary), triage.SUMMARY_LIMIT)
        self.assertEqual(
            (values.confidence_intent, values.confidence_sentiment, values.confidence_language), (0, 0, 0.5)
        )
        frappe.get_doc("HD Ticket", ticket.name).save(ignore_permissions=True)

    def test_an_answer_with_nothing_usable_fails(self):
        self.enable_ai()
        ticket = make_ticket()
        self.run_job(ticket, classification(intent="Made up", sub_intent=None, sentiment="weird", summary=""))
        self.assertEqual(self.triage_values(ticket).status, "Failed")

    def test_a_ticket_queued_before_ai_was_switched_off_is_settled(self):
        self.enable_ai()
        ticket = make_ticket()
        triage.mark_pending(ticket.name)
        frappe.db.set_single_value(names.SETTINGS, "ai_enabled", 0)
        clear_ai_caches()
        self.run_job(ticket)
        self.assertEqual(self.triage_values(ticket).status, "Failed")

    def test_no_sub_reason_means_no_sub_intent(self):
        self.enable_ai()
        ticket = make_ticket()
        self.run_job(ticket, classification(sub_intent=triage.NO_SUB_INTENT))
        values = self.triage_values(ticket)
        self.assertEqual(values.intent, self.intent.name)
        self.assertIsNone(values.sub_intent)

    def test_provider_error_records_failed(self):
        self.enable_ai()
        ticket = make_ticket()
        self.run_job(ticket, error=RuntimeError("boom"))
        values = self.triage_values(ticket)
        self.assertEqual(values.status, "Failed")
        self.assertIn("boom", values.error)

    def test_no_intents_fails_without_a_call(self):
        self.enable_ai()
        ticket = make_ticket()
        frappe.db.set_value(names.TRIAGE_INTENT, {"name": ["is", "set"]}, "enabled", 0)
        clear_ai_caches()
        provider = self.run_job(ticket)
        provider.classify.assert_not_called()
        self.assertEqual(self.triage_values(ticket).error, "No active intents configured.")

    def test_api_returns_the_fields_and_a_failure_error(self):
        self.enable_ai()
        ticket = make_ticket()
        self.run_job(ticket)
        data = get_ticket_triage(ticket.name)
        self.assertEqual((data["status"], data["intent"], data["error"]), ("Completed", "billing_key", None))
        self.assertEqual(data["awaiting_created_triggers"], 0)

        self.run_job(ticket, error=RuntimeError("boom"))
        data = get_ticket_triage(ticket.name)
        self.assertEqual(data["status"], "Failed")
        self.assertIn("boom", data["error"])

    def test_retriage_resets_and_queues(self):
        self.enable_ai()
        ticket = make_ticket()
        self.run_job(ticket)
        self.enqueue.reset_mock()
        retriage_ticket(ticket.name)
        self.assertEqual(self.triage_values(ticket).status, "Pending")
        self.enqueue.assert_called_once()

    def test_the_ticket_text_sent_to_the_model_is_capped(self):
        ticket = make_ticket(description="x" * (triage.TICKET_TEXT_LIMIT * 2))
        self.assertEqual(len(triage.ticket_text(ticket)), triage.TICKET_TEXT_LIMIT)

    def test_intent_options_show_titles_and_store_names(self):
        self.assertIn({"label": INTENT_TITLE, "value": "billing_key"}, get_intent_options())

    def test_sub_intent_options_list_enabled_sub_intents_only(self):
        option = {"label": SUB_INTENT_TITLE, "value": self.sub_intent.name}
        self.assertIn(option, get_sub_intent_options())
        self.sub_intent.enabled = 0
        self.sub_intent.save()
        self.assertNotIn(option, get_sub_intent_options())

    def test_ticket_delete_removes_its_log_rows(self):
        self.enable_ai()
        ticket = make_ticket()
        self.run_job(ticket)
        self.assertTrue(frappe.db.exists(names.TRIAGE_LOG, {"ticket": ticket.name}))
        frappe.delete_doc("HD Ticket", ticket.name, force=True, ignore_permissions=True)
        self.assertFalse(frappe.db.exists(names.TRIAGE_LOG, {"ticket": ticket.name}))


class TestSchema(TriageTestCase):
    def test_sub_intent_included_when_list_non_empty(self):
        schema = triage.build_triage_schema(["a"], ["b"], ["c"])
        self.assertIn("sub_intent", schema["properties"])
        self.assertIn("sub_intent", schema["required"])
        self.assertEqual(schema["properties"]["sub_intent"]["enum"], ["b", triage.NO_SUB_INTENT])

    def test_schema_has_no_null_in_enums_or_types(self):
        """Some providers, Gemini for one, accept only strings in enums."""

        def assert_no_null(node):
            if isinstance(node, dict):
                self.assertNotIn(None, node.get("enum", []))
                self.assertNotIn("null", node.get("type") if isinstance(node.get("type"), list) else [])
                for value in node.values():
                    assert_no_null(value)

        assert_no_null(triage.build_triage_schema(["a"], ["b"], ["c"]))

    def test_sub_intent_omitted_when_list_empty(self):
        schema = triage.build_triage_schema(["a"], [], ["c"])
        self.assertNotIn("sub_intent", schema["properties"])
        self.assertNotIn("sub_intent", schema["required"])


class TestProviders(TriageTestCase):
    def provider(self, **overrides):
        self.enable_ai(**overrides)
        return providers.get_provider(frappe.get_cached_doc(names.SETTINGS))

    def error_reply(self, status, text="", retry_after=None):
        reply = MagicMock(status_code=status, ok=False)
        reply.iter_content.return_value = [text.encode()]
        reply.headers = {"Retry-After": retry_after} if retry_after else {}
        return reply

    def ok_reply(self, body=None):
        reply = MagicMock(status_code=200, ok=True)
        body = body or {
            "model": "m",
            "usage": {"prompt_tokens": 3, "completion_tokens": 4},
            "choices": [{"message": {"content": json.dumps({"intent": "x"})}}],
        }
        reply.iter_content.return_value = [json.dumps(body).encode()]
        return reply

    def request_kwargs(self, **overrides):
        provider = self.provider(**overrides)
        with patch(REQUESTS_POST, return_value=self.ok_reply()) as post:
            provider.classify("prompt", "text", {"type": "object"})
        return post.call_args.kwargs

    def test_openai_compatible_request(self):
        provider = self.provider()
        with patch(REQUESTS_POST, return_value=self.ok_reply()) as post:
            result = provider.classify("prompt", "text", {"type": "object"})
        url = post.call_args.args[0]
        body = post.call_args.kwargs["json"]
        self.assertEqual(url, "https://llm.example.invalid/v1/chat/completions")
        self.assertEqual(body["model"], "test-model")
        self.assertTrue(body["response_format"]["json_schema"]["strict"])
        self.assertEqual(result.classification, {"intent": "x"})
        self.assertEqual((result.tokens_in, result.tokens_out), (3, 4))

    def test_azure_request(self):
        api_version = frappe.get_meta(names.SETTINGS).get_field("api_version").default
        provider = self.provider(provider="Azure OpenAI", api_version=api_version)
        with patch(REQUESTS_POST, return_value=self.ok_reply()) as post:
            provider.classify("prompt", "text", {"type": "object"})
        self.assertEqual(
            post.call_args.args[0],
            f"https://llm.example.invalid/v1/openai/deployments/test-model/chat/completions?api-version={api_version}",
        )
        self.assertIn("api-key", post.call_args.kwargs["headers"])
        self.assertNotIn("model", post.call_args.kwargs["json"])

    def test_extra_headers_and_the_key_placeholder(self):
        set_encrypted_password(names.SETTINGS, names.SETTINGS, "secret-key", "api_key")
        headers = self.request_kwargs(extra_headers="X-Team: support\n\n# a comment\n")["headers"]
        self.assertEqual(headers["X-Team"], "support")
        self.assertEqual(headers["Authorization"], "Bearer secret-key")

        # A header that carries the key replaces the default auth header.
        headers = self.request_kwargs(extra_headers="Ocp-Apim-Subscription-Key: {api_key}")["headers"]
        self.assertEqual(headers["Ocp-Apim-Subscription-Key"], "secret-key")
        self.assertNotIn("Authorization", headers)
        headers = self.request_kwargs(provider="Azure OpenAI", extra_headers="Ocp-Apim-Subscription-Key: {api_key}")[
            "headers"
        ]
        self.assertNotIn("api-key", headers)

    def test_a_malformed_header_line_is_refused(self):
        with self.assertRaises(ValueError):
            self.provider(extra_headers="no colon here")

    def test_the_timeout_setting_is_used(self):
        self.assertEqual(self.request_kwargs(request_timeout=7)["timeout"], 7)
        self.assertEqual(self.request_kwargs(request_timeout=0)["timeout"], providers.TIMEOUT_SECONDS)

    def test_one_retry_on_busy_or_server_errors_and_timeouts(self):
        provider = self.provider()
        with patch("frappe_helpdesk_essentials.ai_triage.providers.time.sleep") as sleep:
            with patch(REQUESTS_POST, side_effect=[self.error_reply(503), self.ok_reply()]) as post:
                self.assertEqual(provider.classify("p", "t", {}).classification, {"intent": "x"})
            self.assertEqual(post.call_count, 2)

            with patch(REQUESTS_POST, side_effect=[self.error_reply(429, retry_after="60"), self.ok_reply()]):
                provider.classify("p", "t", {})
            sleep.assert_called_with(providers.MAX_RETRY_WAIT_SECONDS)

            with patch(REQUESTS_POST, side_effect=[providers.requests.Timeout(), self.ok_reply()]) as post:
                provider.classify("p", "t", {})
            self.assertEqual(post.call_count, 2)

            with (
                patch(REQUESTS_POST, side_effect=[self.error_reply(503), self.error_reply(503)]) as post,
                self.assertRaises(providers.requests.HTTPError),
            ):
                provider.classify("p", "t", {})
            self.assertEqual(post.call_count, 2)

    def test_no_retry_on_a_rejected_request_and_the_reason_is_kept(self):
        provider = self.provider()
        rejected = self.error_reply(400, text='{"error": "Invalid JSON payload: unknown field"}')
        with (
            patch(REQUESTS_POST, side_effect=[rejected]) as post,
            self.assertRaises(providers.requests.HTTPError) as caught,
        ):
            provider.classify("p", "t", {})
        self.assertEqual(post.call_count, 1)
        self.assertIn("unknown field", str(caught.exception))

    def test_an_answer_without_a_classification_fails(self):
        provider = self.provider()
        for body in (
            {"choices": []},
            {"choices": [{"message": {"content": None}}]},
            {"choices": [{"message": {"content": "[1]"}}]},
        ):
            with self.subTest(body=body), patch(REQUESTS_POST, return_value=self.ok_reply(body)):
                with self.assertRaises(ValueError):
                    provider.classify("p", "t", {})

    def test_an_oversized_answer_fails(self):
        provider = self.provider()
        reply = self.ok_reply()
        reply.iter_content.return_value = [b"x" * 65536] * (providers.MAX_RESPONSE_BYTES // 65536 + 2)
        with patch(REQUESTS_POST, return_value=reply), self.assertRaises(ValueError):
            provider.classify("p", "t", {})

    def test_provider_settings_are_checked_on_save(self):
        for field, value in (
            ("endpoint", "llm.example.invalid/v1"),
            ("endpoint", "ftp://llm.example.invalid"),
            ("request_timeout", -1),
            ("request_timeout", 100000),
            ("api_version", "2024 preview&x=1"),
            ("model", "my model"),
            ("extra_headers", "no colon here"),
            ("extra_headers", "Bad Name: value"),
        ):
            settings = frappe.get_doc(names.SETTINGS)
            settings.set(field, value)
            with self.subTest(field=field, value=value), self.assertRaises(frappe.ValidationError):
                settings.save()

    def test_settings_are_tidied_on_save(self):
        settings = frappe.get_doc(names.SETTINGS)
        settings.update({"endpoint": " https://llm.example.invalid/v1 ", "model": "m1 ", "request_timeout": 0})
        settings.save()
        saved = frappe.get_doc(names.SETTINGS)
        self.assertEqual((saved.endpoint, saved.model), ("https://llm.example.invalid/v1", "m1"))
        self.assertEqual(saved.request_timeout, providers.TIMEOUT_SECONDS)

    def test_numbers_sent_as_strings_are_saved(self):
        """The settings page sends its number fields as strings."""
        settings = frappe.get_doc(names.SETTINGS)
        settings.update({"request_timeout": "31", "lock_timeout_minutes": "4"})
        settings.save()
        saved = frappe.get_doc(names.SETTINGS)
        self.assertEqual((saved.request_timeout, saved.lock_timeout_minutes), (31, 4))
        settings.request_timeout = "100000"
        with self.assertRaises(frappe.ValidationError):
            settings.save()

    def test_errors_never_carry_the_key(self):
        set_encrypted_password(names.SETTINGS, names.SETTINGS, "secret-key-123", "api_key")
        provider = self.provider(extra_headers="X-Gateway-Token: gateway-token-456")
        text = "401 bad key secret-key-123 and gateway-token-456 at https://llm.example.invalid/v1?key=secret"
        self.assertEqual(provider.redact(text), "401 bad key *** and *** at https://llm.example.invalid/v1?***")


class TestHeldCreatedPass(TriageTestCase):
    def setUp(self):
        super().setUp()
        self.enable_ai(require_triage_before_triggers=1)
        make_trigger(
            [
                ["Ticket", "_ticket_event", "is", "created"],
                ["Ticket", names.TRIAGE_INTENT_FIELD, "==", "billing_key"],
            ],
            actions=[add_tag("billing-by-ai")],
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
        created_minutes_ago(ticket, 10)
        self.run_job(ticket)
        self.assertFalse(rules_bridge.is_created_pass_pending(ticket.name))
        self.assertNotIn("billing-by-ai", tags(ticket.name))

    def test_sweep_releases_passes_past_the_timeout(self):
        late, fresh = make_ticket("late"), make_ticket("fresh")
        created_minutes_ago(late, 10)
        logs_before = skipped_pass_logs(late)
        gate.release_expired_passes()
        self.assertFalse(rules_bridge.is_created_pass_pending(late.name))
        self.assertTrue(rules_bridge.is_created_pass_pending(fresh.name))
        self.assertNotIn("billing-by-ai", tags(late.name))
        self.assertEqual(skipped_pass_logs(late), logs_before + 1)

    def test_a_pass_released_after_the_timeout_is_logged(self):
        ticket = make_ticket()
        created_minutes_ago(ticket, 10)
        logs_before = skipped_pass_logs(ticket)
        self.run_job(ticket)
        self.assertEqual(skipped_pass_logs(ticket), logs_before + 1)

    def test_a_zero_timeout_does_not_hold_the_created_pass(self):
        self.enable_ai(require_triage_before_triggers=1, lock_timeout_minutes=0)
        make_trigger([["Ticket", "_ticket_event", "is", "created"]], actions=[add_tag("created")], label="any")
        ticket = make_ticket()
        self.assertFalse(rules_bridge.is_created_pass_pending(ticket.name))
        self.assertIn("created", tags(ticket.name))


class TestFreeze(TriageTestCase):
    def setUp(self):
        super().setUp()
        self.enable_ai(require_triage_before_triggers=1)
        make_agent(AGENT)
        self.ticket = make_ticket()
        reset_rule_state()

    def save_ticket(self):
        ticket = frappe.get_doc("HD Ticket", self.ticket.name)
        ticket.priority = "High"
        ticket.save(ignore_permissions=True)

    def priority(self):
        return frappe.db.get_value("HD Ticket", self.ticket.name, "priority")

    def add_comment(self):
        frappe.get_doc({"doctype": "Comment", **note_filters(self.ticket.name, content="<p>x</p>")}).insert(
            ignore_permissions=True
        )

    def test_agent_writes_wait_for_triage(self):
        for write in (self.save_ticket, self.add_comment):
            with self.subTest(write=write.__name__), self.assertRaises(frappe.ValidationError), as_user(AGENT):
                write()

    def test_another_tickets_insert_does_not_lift_the_freeze(self):
        frappe.local.hdx_triage_inserting = {"some other ticket"}
        with self.assertRaises(frappe.ValidationError), as_user(AGENT):
            self.save_ticket()

    def test_freeze_lifts_after_the_timeout(self):
        created_minutes_ago(self.ticket, 10)
        self.assertFalse(gate.is_agent_freeze_active(self.ticket.name))
        with as_user(AGENT):
            self.save_ticket()
        self.assertEqual(self.priority(), "High")

    def test_customer_replies_are_not_frozen(self):
        self.assertTrue(gate.is_agent_freeze_active(self.ticket.name))
        reply = receive_email(self.ticket)
        self.assertTrue(frappe.db.exists("Communication", reply.name))
        # The reply went in while the freeze still held.
        self.assertTrue(gate.is_agent_freeze_active(self.ticket.name))

    def test_rule_writes_are_not_frozen(self):
        frappe.flags.hdx_in_rules = True
        try:
            with as_user(AGENT):
                self.save_ticket()
        finally:
            frappe.flags.hdx_in_rules = False
        self.assertEqual(self.priority(), "High")

    def test_macros_wait_too(self):
        macro = make_macro([macro_action("priority", "High")], label="freeze")
        with self.assertRaises(frappe.ValidationError), as_user(AGENT):
            rule_macros.submit_ticket_changes(self.ticket.name, macro_name=macro.name)


class TestRulesMacrosViews(TriageTestCase):
    """Conditions, automations, actions, macros and views treat the AI fields like any ticket field."""

    def setUp(self):
        super().setUp()
        self.enable_ai()
        self.ticket = make_ticket()
        self.run_job(self.ticket)
        reset_rule_state()

    def test_conditions_on_the_ai_fields(self):
        make_trigger(
            [
                ON_UPDATED,
                ["Ticket", names.TRIAGE_INTENT_FIELD, "==", "billing_key"],
                ["Ticket", names.TRIAGE_INTENT_CONFIDENCE, ">", "0.5"],
            ],
            actions=[add_tag("billing-ai")],
        )
        process_triggers(frappe.get_doc("HD Ticket", self.ticket.name), event="updated")
        self.assertIn("billing-ai", tags(self.ticket.name))

    def test_the_job_changing_a_field_runs_the_updated_pass_with_the_change(self):
        negative = "Negative"  # One of the app's default sentiments.
        if not frappe.db.exists(names.TRIAGE_SENTIMENT, negative):
            frappe.get_doc({"doctype": names.TRIAGE_SENTIMENT, "icon": ""}).insert(set_name=negative)
        clear_ai_caches()
        make_trigger(
            [ON_UPDATED, ["Ticket", names.TRIAGE_SENTIMENT_FIELD, "changed_to", negative]],
            actions=[add_tag("turned-negative")],
        )
        self.run_job(self.ticket, classification(sentiment=negative))
        self.assertIn("turned-negative", tags(self.ticket.name))

    def test_a_failed_retriage_runs_the_updated_pass(self):
        make_trigger(
            [ON_UPDATED, ["Ticket", names.TRIAGE_STATUS, "changed_to", "Failed"]],
            actions=[add_tag("triage-failed")],
        )
        triage.mark_pending(self.ticket.name)
        self.run_job(self.ticket, error=RuntimeError("boom"))
        self.assertIn("triage-failed", tags(self.ticket.name))
        # The previous classification is kept.
        self.assertEqual(frappe.db.get_value("HD Ticket", self.ticket.name, names.TRIAGE_INTENT_FIELD), "billing_key")

    def test_an_agent_edit_runs_the_updated_pass(self):
        make_trigger(
            [["Ticket", names.TRIAGE_SENTIMENT_FIELD, "==", SENTIMENT], ON_UPDATED],
            actions=[add_tag("calm-customer")],
        )
        ticket = frappe.get_doc("HD Ticket", self.ticket.name)
        ticket.set(names.TRIAGE_SUMMARY, "edited")
        ticket.save()
        self.assertIn("calm-customer", tags(self.ticket.name))

    def test_automations_query_the_fields_directly(self):
        ticket_table = frappe.qb.DocType("HD Ticket")
        criterion = _build_condition(["Ticket", names.TRIAGE_INTENT_FIELD, "==", "billing_key"], ticket_table)
        self.assertIsNotNone(criterion)
        matches = frappe.qb.from_(ticket_table).select(ticket_table.name).where(criterion).run(pluck=True)
        self.assertIn(self.ticket.name, matches)

    def test_rule_actions_set_ai_fields_but_not_the_jobs_own(self):
        with self.assertRaises(frappe.ValidationError):
            make_trigger([ON_UPDATED], actions=[action("Ticket", names.TRIAGE_STATUS, "Failed")], label="bad")
        make_trigger(
            [ON_UPDATED],
            actions=[
                action("Ticket", names.TRIAGE_PRIORITY, "urgent"),
                action("Ticket", names.TRIAGE_STATUS, "Failed"),
            ],
            skip_validation=True,
        )
        process_triggers(frappe.get_doc("HD Ticket", self.ticket.name), event="updated")
        values = self.triage_values(self.ticket)
        self.assertEqual((values.priority, values.status), ("urgent", "Completed"))

    def test_macros_set_ai_fields_but_not_the_jobs_own(self):
        macro = make_macro([macro_action(names.TRIAGE_LANGUAGE, "German")], label="triage macro")
        rule_macros.submit_ticket_changes(self.ticket.name, macro_name=macro.name)
        self.assertEqual(self.triage_values(self.ticket).language, "German")
        with self.assertRaises(frappe.ValidationError):
            make_macro([macro_action(names.TRIAGE_STATUS, "Failed")], label="bad")

    def test_block_macros_while_retriage_is_pending(self):
        self.enable_ai(block_macros_while_pending=1)
        triage.mark_pending(self.ticket.name)
        macro = make_macro([macro_action("priority", "High")], label="blocked")
        with self.assertRaises(frappe.ValidationError):
            rule_macros.submit_ticket_changes(self.ticket.name, macro_name=macro.name)

    def test_views_filter_on_the_fields_and_customers_are_not_offered_them(self):
        agent_fields = {field["fieldname"] for field in get_filterable_fields("HD Ticket")}
        self.assertTrue({names.TRIAGE_INTENT_FIELD, names.TRIAGE_SENTIMENT_FIELD, names.TRIAGE_STATUS} <= agent_fields)
        portal_fields = {
            field["fieldname"] for field in get_filterable_fields("HD Ticket", show_customer_portal_fields=True)
        }
        self.assertFalse(portal_fields & set(names.TRIAGE_TICKET_FIELDS.values()))

        other = make_ticket("other")
        matches = frappe.get_all("HD Ticket", filters={names.TRIAGE_INTENT_FIELD: "billing_key"}, pluck="name")
        self.assertIn(self.ticket.name, matches)
        self.assertNotIn(other.name, matches)


class TestTriagePermissions(TriageTestCase):
    """Customers read and write their own tickets, but never the AI fields."""

    def setUp(self):
        super().setUp()
        self.enable_ai()
        make_user(CUSTOMER, roles=("HD Customer",), user_type="Website User")
        self.ticket = make_ticket(raised_by=CUSTOMER)
        self.run_job(self.ticket)

    def test_customers_cannot_read_the_fields(self):
        with as_user(CUSTOMER):
            self.assertTrue(frappe.has_permission("HD Ticket", "read", self.ticket.name))
            ticket = frappe.get_doc("HD Ticket", self.ticket.name)
            ticket.apply_fieldlevel_read_permissions()
            listed = frappe.get_list("HD Ticket", {"name": self.ticket.name}, ["name", names.TRIAGE_SUMMARY])
            portal = get_one(self.ticket.name)  # Helpdesk's customer portal ticket page
            api_result = get_ticket_triage(self.ticket.name)

        self.assertIsNone(ticket.get(names.TRIAGE_SUMMARY))
        self.assertIsNone(listed[0].get(names.TRIAGE_SUMMARY))
        self.assertFalse(set(names.TRIAGE_TICKET_FIELDS.values()) & set(portal))
        self.assertIsNone(api_result)
        self.assertEqual(frappe.db.get_value("HD Ticket", self.ticket.name, names.TRIAGE_SUMMARY), SUMMARY)

    def test_customers_cannot_write_the_fields(self):
        with as_user(CUSTOMER):
            ticket = frappe.get_doc("HD Ticket", self.ticket.name)
            ticket.set(names.TRIAGE_SENTIMENT_FIELD, None)
            ticket.set(names.TRIAGE_SUMMARY, "changed by the customer")
            # Helpdesk refuses a customer's change to a field they cannot write.
            with self.assertRaises(frappe.PermissionError):
                ticket.save()
        values = self.triage_values(self.ticket)
        self.assertEqual((values.sentiment, values.summary), (SENTIMENT, SUMMARY))

    def test_a_customers_save_returns_no_ai_values(self):
        priority = frappe.db.get_value("HD Ticket", self.ticket.name, "priority")
        with as_user(CUSTOMER):
            saved = frappe.client.set_value("HD Ticket", self.ticket.name, "priority", priority)
        ai_fields = set(names.TRIAGE_TICKET_FIELDS.values())
        self.assertFalse({key: value for key, value in saved.items() if key in ai_fields and value})

        # The stored values are untouched, and an agent's save still returns them.
        self.assertEqual(self.triage_values(self.ticket).summary, SUMMARY)
        ticket = frappe.get_doc("HD Ticket", self.ticket.name)
        ticket.save()
        self.assertEqual(ticket.get(names.TRIAGE_SUMMARY), SUMMARY)

    def test_versions_leave_the_fields_out(self):
        before = frappe.get_doc("HD Ticket", self.ticket.name)
        after = frappe.get_doc("HD Ticket", self.ticket.name)
        after.set(names.TRIAGE_SUMMARY, "edited by an agent")
        after.set("subject", "new subject")
        version = frappe.new_doc("Version")
        version.update_version_info(before, after)
        version.insert(ignore_permissions=True)
        changed_fields = {change[0] for change in frappe.parse_json(version.data)["changed"]}
        self.assertEqual(changed_fields, {"subject"})

    def test_the_log_is_for_agents(self):
        log = frappe.get_doc(names.TRIAGE_LOG, {"ticket": self.ticket.name})
        self.assertEqual(permission_query(CUSTOMER), "1=0")
        self.assertFalse(has_permission(log, "read", CUSTOMER))
        self.assertTrue(has_permission(log, "read", "Administrator"))

    def test_agents_list_only_the_logs_of_tickets_they_may_see(self):
        """With tickets restricted to the agent's teams, the log list is restricted the same way."""
        make_agent(AGENT)
        make_team(f"{PREFIX}other team", ["Administrator"])
        frappe.db.set_value("HD Ticket", self.ticket.name, "agent_group", f"{PREFIX}other team")
        frappe.db.set_single_value("HD Settings", "restrict_tickets_by_agent_group", 1)
        with as_user(AGENT):
            self.assertFalse(frappe.has_permission("HD Ticket", "read", self.ticket.name))
            listed = frappe.get_list(names.TRIAGE_LOG, filters={"ticket": self.ticket.name}, pluck="name")
        self.assertEqual(listed, [])
        self.assertTrue(frappe.get_all(names.TRIAGE_LOG, filters={"ticket": self.ticket.name}))
