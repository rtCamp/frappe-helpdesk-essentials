"""The triage job: classify a ticket with the configured provider, write the result to the ticket's `hdx_*`
fields and log the run in HDX Triage Log."""

import json
from datetime import datetime
from typing import Any

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import now_datetime
from frappe.utils.caching import redis_cache

from frappe_helpdesk_essentials.ai_triage.prompts import DEFAULT_PROMPT, normalize_language
from frappe_helpdesk_essentials.ai_triage.providers import get_provider
from frappe_helpdesk_essentials.ai_triage.settings import get_triage_settings, lock_timeout_minutes
from frappe_helpdesk_essentials.common import names, rules_bridge

QUEUE = "long"
REALTIME_EVENT = "hdx:triage_complete"
# The model's answer for "no specific sub-reason"; it maps to an empty sub-intent.
NO_SUB_INTENT = "(none)"
logger = frappe.logger("hdx-ai-triage")


# Intents and sub-intents are named by title or by an explicit key. The model always sees titles, and a title
# it returns is mapped back to the record's name.


@redis_cache()
def get_active_intents() -> dict[str, str]:
    """{title: name} of enabled intents."""
    rows = frappe.get_all(names.TRIAGE_INTENT, {"enabled": 1}, ["name", "title"], order_by="title asc")
    return {row.title or row.name: row.name for row in rows}


@redis_cache()
def get_active_sub_intents() -> dict[str, str]:
    """{title: name} of enabled sub-intents."""
    rows = frappe.get_all(names.TRIAGE_SUB_INTENT, {"enabled": 1}, ["name", "title"], order_by="title asc")
    return {row.title or row.name: row.name for row in rows}


@redis_cache()
def get_active_sentiments() -> list[str]:
    return frappe.get_all(names.TRIAGE_SENTIMENT, pluck="name", order_by="name asc")


def clear_catalogue_cache() -> None:
    cached_functions = (get_active_intents, get_active_sub_intents, get_active_sentiments)
    for cached_function in cached_functions:
        cached_function.clear_cache()
    # frappe's clear_cache removes the Redis keys but leaves this process's copies in frappe.local.cache, so
    # the rest of the request (a test, a bulk import) would still read the old catalogue.
    markers = [f"{function.__module__}.{function.__qualname__}::" for function in cached_functions]
    local_cache = getattr(frappe.local, "cache", None) or {}
    for key in list(local_cache):
        text = key.decode(errors="ignore") if isinstance(key, bytes) else str(key)
        if any(marker in text for marker in markers):
            local_cache.pop(key, None)


class CatalogueDocument(Document):
    """An intent, sub-intent or sentiment: a change reaches the cached catalogue once committed."""

    def on_update(self) -> None:
        frappe.db.after_commit.add(clear_catalogue_cache)

    def on_trash(self) -> None:
        frappe.db.after_commit.add(clear_catalogue_cache)

    def after_rename(self, *args: Any, **kwargs: Any) -> None:
        frappe.db.after_commit.add(clear_catalogue_cache)


class TitledCatalogueDocument(CatalogueDocument):
    """An intent or sub-intent, named by its title unless inserted with an explicit name."""

    def autoname(self) -> None:
        if not self.name:
            self.name = self.title

    @staticmethod
    def default_list_data() -> dict:
        return {
            "columns": [
                {"label": "Title", "type": "Data", "key": "title", "width": "20rem"},
                {"label": "Description", "type": "Data", "key": "description", "width": "20rem"},
                {"label": "Status", "type": "Check", "key": "enabled", "width": "8rem"},
            ],
            "rows": ["name", "title", "description", "enabled"],
        }


def build_triage_schema(intents: list[str], sub_intents: list[str], sentiments: list[str]) -> dict:
    """The strict JSON schema the model answers in.

    Intent, sub-intent and sentiment are enums of the configured records. sub_intent is left out when there are
    no sub-intents, since strict mode rejects an empty enum.
    """
    schema = {
        "type": "object",
        "properties": {
            "intent": {
                "type": "string",
                "description": "The primary reason the customer is reaching out.",
                "enum": intents,
            },
            # A string enum with a "none" choice instead of null: providers differ on null in an enum, and
            # Gemini documents string enums only.
            "sub_intent": {
                "type": "string",
                "description": (
                    "The specific sub-reason for the ticket, chosen from the list; "
                    f'"{NO_SUB_INTENT}" if the ticket has no specific sub-reason.'
                ),
                "enum": [*sub_intents, NO_SUB_INTENT],
            },
            "sentiment": {
                "type": "string",
                "description": "The emotional tone of the ticket text, calibrated for customer service.",
                "enum": sentiments,
            },
            "language": {
                "type": "string",
                "description": (
                    "The full name of the primary language used in the ticket (e.g., 'English', 'Spanish', 'French')."
                ),
            },
            "priority": {
                "type": "string",
                "description": "Suggested ticket priority based on intent urgency and sentiment.",
                "enum": ["low", "normal", "high", "urgent"],
            },
            "summary": {
                "type": "string",
                "description": "A concise one-line summary of the ticket for agent quick-scan.",
            },
            "confidence": {
                "type": "object",
                "description": "Per-field confidence scores.",
                "properties": {
                    "intent": {
                        "type": "number",
                        "description": "Confidence in the intent classification, 0.0 to 1.0.",
                    },
                    "sentiment": {
                        "type": "number",
                        "description": "Confidence in the sentiment classification, 0.0 to 1.0.",
                    },
                    "language": {
                        "type": "number",
                        "description": "Confidence in the language detection, 0.0 to 1.0.",
                    },
                },
                "required": ["intent", "sentiment", "language"],
                "additionalProperties": False,
            },
        },
        "required": ["intent", "sub_intent", "sentiment", "language", "priority", "summary", "confidence"],
        "additionalProperties": False,
    }
    if not sub_intents:
        del schema["properties"]["sub_intent"]
        schema["required"].remove("sub_intent")
    return schema


def triage_status(ticket_name: str | int) -> str | None:
    """The ticket's triage status (Pending, Completed or Failed); None when it was never triaged."""
    return frappe.db.get_value("HD Ticket", str(ticket_name), names.TRIAGE_STATUS) or None


def mark_pending(ticket_name: str | int) -> None:
    """Set the ticket's triage status to Pending with a plain write: no save, no rules, no modified bump."""
    frappe.db.set_value("HD Ticket", str(ticket_name), names.TRIAGE_STATUS, "Pending", update_modified=False)


def enqueue_triage(ticket_name: str | int) -> None:
    """Queue the triage job on the `long` queue, unless one is already queued for the ticket."""
    frappe.enqueue(
        "frappe_helpdesk_essentials.ai_triage.triage.run_triage",
        queue=QUEUE,
        job_id=f"hdx_triage::{frappe.local.site}::{ticket_name}",
        deduplicate=True,
        enqueue_after_commit=True,
        ticket_name=str(ticket_name),
    )


# Keeps one ticket's prompt, and its cost, bounded; the opening of a ticket carries what triage needs.
TICKET_TEXT_LIMIT = 20000


def ticket_text(ticket: Document) -> str:
    text = f"Subject: {ticket.subject}\n\n{frappe.utils.strip_html(ticket.description or '')}"
    return text[:TICKET_TEXT_LIMIT]


def run_triage(ticket_name: str | int) -> None:
    """Background job: classify the ticket and record the outcome.

    `_settle` releases the held "created" trigger pass once this attempt records Completed or Failed. A run with
    AI triage off writes nothing and leaves the pass owed.
    """
    ticket_name = str(ticket_name)
    settings = None
    try:
        settings = get_triage_settings()
        if not settings:
            logger.info(f"AI triage is off; ticket {ticket_name} skipped")
            if triage_status(ticket_name) == "Pending":
                # Queued before AI triage was switched off: settle it, so it is not left pending for good.
                _record_failure(ticket_name, _("AI triage was switched off before this ticket was triaged."))
            return

        intents = get_active_intents()
        sub_intents = get_active_sub_intents()
        sentiments = get_active_sentiments()
        if not intents:
            _record_failure(ticket_name, _("No active intents configured."))
            return
        if not sentiments:
            _record_failure(ticket_name, _("No active sentiments configured."))
            return

        ticket = frappe.get_doc("HD Ticket", ticket_name)
        if ticket.status == "Closed":
            _record_failure(ticket_name, _("Cannot triage a closed ticket. Reopen it first."))
            return
        schema = build_triage_schema(list(intents), list(sub_intents), sentiments)
        result = get_provider(settings).classify(
            settings.prompt_template or DEFAULT_PROMPT, ticket_text(ticket), schema
        )
        result_values = {
            "status": "Completed",
            **clean_classification(result.classification, intents, sub_intents, sentiments),
        }
        run = {
            "raw_response": json.dumps(result.raw),
            "model": result.model,
            "tokens_in": result.tokens_in,
            "tokens_out": result.tokens_out,
        }
        _record(ticket_name, result_values, run)
        logger.info(f"Ticket {ticket_name} triaged: intent={result_values['intent']}")
    except Exception as e:
        try:
            frappe.db.rollback()
        except Exception:
            # The connection itself failed (an answer too big for the database, say); without a new one the
            # failure below could not be recorded and the ticket would stay pending.
            frappe.db.connect()
        error = _redacted(str(e), settings)
        logger.error(f"Triage of ticket {ticket_name} failed: {error}")
        _record_failure(ticket_name, error)
        # Background job: persist the failure after the rollback above.
        frappe.db.commit()  # nosemgrep
    finally:
        _settle(ticket_name)


LANGUAGE_LIMIT = 140  # A Data field
SUMMARY_LIMIT = 1000  # A one-line summary; more is not one, and a Small Text column has a limit


def clean_classification(
    classification: dict, intents: dict[str, str], sub_intents: dict[str, str], sentiments: list[str]
) -> dict:
    """The model's answer as ticket values: labels that are not configured, a priority the field does not
    offer and confidences that are not numbers between 0 and 1 are left out, and text is cut to what the
    fields hold, so one odd value does not fail the whole triage.

    Raises ValueError when nothing usable is left.
    """

    def label(value: object, choices: dict[str, str]) -> str | None:
        lowered = {title.lower(): name for title, name in choices.items()}
        return lowered.get(str(value or "").strip().lower())

    def confidence(value: object) -> float:
        try:
            number = float(value)
        except TypeError, ValueError:
            return 0
        return number if 0 <= number <= 1 else 0

    priority_options = frappe.get_meta("HD Ticket").get_options(names.TRIAGE_PRIORITY).split("\n")
    priority = str(classification.get("priority") or "").strip().lower()
    confidences = classification.get("confidence")
    confidences = confidences if isinstance(confidences, dict) else {}
    values = {
        "intent": label(classification.get("intent"), intents),
        "sub_intent": label(classification.get("sub_intent"), sub_intents),
        "sentiment": label(classification.get("sentiment"), {name: name for name in sentiments}),
        "language": normalize_language(str(classification.get("language") or ""))[:LANGUAGE_LIMIT],
        "priority": priority if priority in priority_options else "",
        "summary": str(classification.get("summary") or "")[:SUMMARY_LIMIT],
        "confidence_intent": confidence(confidences.get("intent")),
        "confidence_sentiment": confidence(confidences.get("sentiment")),
        "confidence_language": confidence(confidences.get("language")),
    }
    if not (values["intent"] or values["sentiment"] or values["summary"]):
        raise ValueError(_("The AI provider's answer has no intent, sentiment or summary."))
    return values


def _redacted(text: str, settings: object) -> str:
    """Error text without the provider's secrets; the triage log is readable by every agent."""
    if not settings:
        return text
    try:
        return get_provider(settings).redact(text)
    except Exception:
        return _("The AI provider request failed.")


def _settle(ticket_name: str) -> None:
    """Release the held "created" pass once triage has an outcome, and notify open ticket pages.

    A pass released after the freeze timeout is claimed but not run: the ticket has been worked on since, so its
    creation-time rules would act on stale data.
    """
    if triage_status(ticket_name) in ("Completed", "Failed"):
        try:
            fire = not has_lock_deadline_passed(ticket_name)
            if rules_bridge.run_deferred_created_pass(ticket_name, fire=fire) and not fire:
                log_dropped_created_pass(ticket_name, "its triage finished after the timeout")
        except Exception:
            _log_ticket_error("AI triage: held trigger pass failed", ticket_name, frappe.get_traceback())
    frappe.publish_realtime(
        REALTIME_EVENT,
        {"ticket_id": ticket_name},
        room=f"open_doc:HD Ticket/{ticket_name}",
        after_commit=True,
    )
    # Background job: commit so the realtime event and released pass take effect.
    frappe.db.commit()  # nosemgrep


def _record(ticket_name: str, values: dict, run: dict) -> None:
    """Write a completed triage: the result on the ticket, a log row, then the ticket's "updated" trigger pass.

    The "updated" pass is skipped while the held "created" pass is owed; `_settle` releases that one.
    """
    before = frappe.get_doc("HD Ticket", ticket_name)
    # Not a ticket save: no SLA, assignment or notification logic, and no "modified" conflict for an agent with
    # the ticket open. The trigger pass below compares against the ticket as it was before.
    frappe.db.set_value(
        "HD Ticket",
        ticket_name,
        {names.TRIAGE_TICKET_FIELDS[key]: value for key, value in values.items()},
        update_modified=False,
    )
    _log(ticket_name, {**values, **run, "error": ""})
    # Background job: the result is kept even if the trigger pass below fails.
    frappe.db.commit()  # nosemgrep
    if not rules_bridge.is_created_pass_pending(ticket_name):
        try:
            rules_bridge.run_updated_pass(ticket_name, before_doc=before)
        except Exception:
            _log_ticket_error("AI triage: trigger pass after triage failed", ticket_name, frappe.get_traceback())
        # Background job: persist what the trigger pass wrote.
        frappe.db.commit()  # nosemgrep


def _record_failure(ticket_name: str, error: str) -> None:
    """Write a failed triage: the ticket's status, a log row with the error and the "updated" trigger pass.

    The trigger pass runs as in `_record`, so rules on `hdx_triage_status` see the failure. Earlier results stay
    on the ticket.
    """
    try:
        if not frappe.db.exists("HD Ticket", ticket_name):
            return
        before = frappe.get_doc("HD Ticket", ticket_name)
        frappe.db.set_value("HD Ticket", ticket_name, names.TRIAGE_STATUS, "Failed", update_modified=False)
        _log(ticket_name, {"status": "Failed", "error": error})
    except Exception as e:
        logger.error(f"Could not record triage status for ticket {ticket_name}: {e}")
        return
    if not rules_bridge.is_created_pass_pending(ticket_name):
        try:
            rules_bridge.run_updated_pass(ticket_name, before_doc=before)
        except Exception:
            _log_ticket_error(
                "AI triage: trigger pass after a failed triage failed", ticket_name, frappe.get_traceback()
            )


def _log_ticket_error(title: str, ticket_name: str, message: str) -> None:
    """An Error Log entry about one ticket. The title carries no ticket id, so the entries group by cause."""
    frappe.log_error(
        title=title,
        message=f"Ticket {ticket_name}: {message}",
        reference_doctype="HD Ticket",
        reference_name=ticket_name,
    )


def _log(ticket_name: str, values: dict) -> None:
    # Runs in a background job as Administrator or the enqueuing user; the log is system-owned.
    frappe.get_doc({"doctype": names.TRIAGE_LOG, "ticket": ticket_name, "triaged_at": now_datetime(), **values}).insert(
        ignore_permissions=True
    )


def get_lock_deadline(ticket_name: str | int) -> datetime | None:
    creation = frappe.db.get_value("HD Ticket", str(ticket_name), "creation")
    if not creation:
        return None
    return frappe.utils.add_to_date(creation, minutes=lock_timeout_minutes())


def has_lock_deadline_passed(ticket_name: str | int) -> bool:
    deadline = get_lock_deadline(ticket_name)
    return bool(deadline) and now_datetime() > deadline


def get_lock_seconds_remaining(ticket_name: str | int) -> int | None:
    deadline = get_lock_deadline(ticket_name)
    if not deadline:
        return None
    return max(0, round((deadline - now_datetime()).total_seconds()))


DROPPED_PASS_TITLE = "AI triage: created triggers skipped"


def log_dropped_created_pass(ticket_name: str, reason: str) -> None:
    """Record in the Error Log that a held "created" trigger pass was released without running."""
    _log_ticket_error(
        DROPPED_PASS_TITLE,
        ticket_name,
        'the "created" triggers were held for AI triage and released without running, because '
        f"{reason} (Triage Timeout (Minutes) = {lock_timeout_minutes()}). Raise the timeout in HDX Settings if "
        "triage often takes longer.",
    )
