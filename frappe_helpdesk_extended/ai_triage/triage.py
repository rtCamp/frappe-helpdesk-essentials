"""The triage job: classify a ticket with the configured provider and write its HDX Ticket Triage row."""

import json
from datetime import datetime

import frappe
from frappe.model.document import Document
from frappe.utils import now_datetime
from frappe.utils.caching import redis_cache

from frappe_helpdesk_extended.ai_triage.prompts import DEFAULT_PROMPT, normalize_language
from frappe_helpdesk_extended.ai_triage.providers import get_provider
from frappe_helpdesk_extended.ai_triage.settings import get_triage_settings, lock_timeout_minutes
from frappe_helpdesk_extended.common import names, rules_bridge

QUEUE = "long"
REALTIME_EVENT = "hdx:triage_complete"
# The model's answer for "no specific sub-reason"; it maps to no sub-intent
NO_SUB_INTENT = "(none)"
logger = frappe.logger("hdx-ai-triage")


# Catalogue --------------------------------------------------------------------
#
# Intents and sub-intents are named by title, or by an explicit key; the model always sees titles, and a
# title it returns is mapped back to the record's name.


@redis_cache()
def get_active_intents() -> dict[str, str]:
    """{title: name} of enabled intents."""
    rows = frappe.get_all(names.TRIAGE_INTENT, {"enabled": 1}, ["name", "title"], order_by="title asc")
    return {r.title or r.name: r.name for r in rows}


@redis_cache()
def get_active_sub_intents() -> dict[str, str]:
    """{title: name} of enabled sub-intents."""
    rows = frappe.get_all(names.TRIAGE_SUB_INTENT, {"enabled": 1}, ["name", "title"], order_by="title asc")
    return {r.title or r.name: r.name for r in rows}


@redis_cache()
def get_active_sentiments() -> list[str]:
    return frappe.get_all(names.TRIAGE_SENTIMENT, pluck="name", order_by="name asc")


def clear_catalogue_cache() -> None:
    for fn in (get_active_intents, get_active_sub_intents, get_active_sentiments):
        fn.clear_cache()


def build_triage_schema(intents: list[str], sub_intents: list[str], sentiments: list[str]) -> dict:
    """The strict JSON schema the model answers in. Intent, sub-intent and sentiment are enums of the configured
    records; sub_intent is left out when there are none, since strict mode rejects an empty enum."""
    schema = {
        "type": "object",
        "properties": {
            "intent": {
                "type": "string",
                "description": "The primary reason the customer is reaching out.",
                "enum": intents,
            },
            # A plain string enum with a "none" choice, not null: providers differ on null in an enum (Gemini
            # documents string enums only), and a string enum works everywhere.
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


# Job --------------------------------------------------------------------------


def triage_name_for(ticket_name: str | int) -> str | None:
    return frappe.db.get_value(names.TICKET_TRIAGE, {"ticket": str(ticket_name)}, "name")


def enqueue_triage(ticket_name: str | int) -> None:
    """One job per ticket on the `long` queue; a job already queued for the ticket is not duplicated."""
    frappe.enqueue(
        "frappe_helpdesk_extended.ai_triage.triage.run_triage",
        queue=QUEUE,
        job_id=f"hdx_triage::{frappe.local.site}::{ticket_name}",
        deduplicate=True,
        enqueue_after_commit=True,
        ticket_name=str(ticket_name),
    )


def ticket_text(ticket: Document) -> str:
    return f"Subject: {ticket.subject}\n\n{frappe.utils.strip_html(ticket.description or '')}"


def run_triage(ticket_name: str | int) -> None:
    """Background job: classify the ticket and record the outcome.

    The held "created" trigger pass is released (`_settle`) once this attempt records Completed or Failed;
    a disabled run writes nothing and leaves it owed.
    """
    ticket_name = str(ticket_name)
    try:
        settings = get_triage_settings()
        if not settings:
            logger.info(f"AI triage is off; ticket {ticket_name} skipped")
            return

        intents = get_active_intents()
        sub_intents = get_active_sub_intents()
        sentiments = get_active_sentiments()
        if not intents:
            _update_triage_status(ticket_name, "Failed", error="No active intents configured")
            return
        if not sentiments:
            _update_triage_status(ticket_name, "Failed", error="No active sentiments configured")
            return

        ticket = frappe.get_doc("HD Ticket", ticket_name)
        schema = build_triage_schema(list(intents), list(sub_intents), sentiments)
        result = get_provider(settings).classify(
            settings.prompt_template or DEFAULT_PROMPT, ticket_text(ticket), schema
        )
        classification = result.classification
        confidence = classification.get("confidence") or {}
        sentiment = classification.get("sentiment")

        triage_name = triage_name_for(ticket_name)
        triage = (
            frappe.get_doc(names.TICKET_TRIAGE, triage_name)
            if triage_name
            else frappe.new_doc(names.TICKET_TRIAGE, ticket=ticket_name)
        )
        triage.update(
            {
                "status": "Completed",
                "intent": intents.get(classification.get("intent") or ""),
                "sub_intent": sub_intents.get(classification.get("sub_intent") or ""),
                "sentiment": sentiment if sentiment in sentiments else None,
                "language": normalize_language(classification.get("language") or ""),
                "priority": classification.get("priority") or "",
                "summary": classification.get("summary") or "",
                "confidence_intent": confidence.get("intent") or 0,
                "confidence_sentiment": confidence.get("sentiment") or 0,
                "confidence_language": confidence.get("language") or 0,
                "raw_response": json.dumps(result.raw),
                "model": result.model,
                "tokens_in": result.tokens_in,
                "tokens_out": result.tokens_out,
                "triaged_at": now_datetime(),
                "error": "",
            }
        )
        # Runs in a background job as Administrator or the enqueuing user; the triage row is system-owned.
        triage.flags.ignore_permissions = True
        triage.save()
        frappe.db.commit()  # nosemgrep
        logger.info(f"Ticket {ticket_name} triaged: intent={triage.intent}")
    except Exception as e:
        frappe.db.rollback()
        logger.error(f"Triage of ticket {ticket_name} failed: {e}")
        _update_triage_status(ticket_name, "Failed", error=str(e))
        frappe.db.commit()  # nosemgrep
    finally:
        _settle(ticket_name)


def _settle(ticket_name: str) -> None:
    """Release the held "created" pass once triage has an outcome, and tell open ticket pages.

    A pass released after the freeze timeout is claimed but not run: the ticket has been worked on since, so
    its creation-time rules would act on a stale picture.
    """
    status = frappe.db.get_value(names.TICKET_TRIAGE, {"ticket": ticket_name}, "status")
    if status in ("Completed", "Failed"):
        try:
            rules_bridge.run_deferred_created_pass(ticket_name, fire=not has_lock_deadline_passed(ticket_name))
        except Exception:
            frappe.log_error(
                title=f"AI triage: held trigger pass for ticket {ticket_name} failed",
                message=frappe.get_traceback(),
            )
    frappe.publish_realtime(
        REALTIME_EVENT,
        {"ticket_id": ticket_name},
        room=f"open_doc:HD Ticket/{ticket_name}",
        after_commit=True,
    )
    frappe.db.commit()  # nosemgrep


def _update_triage_status(ticket_name: str, status: str, error: str = "") -> None:
    """Record an outcome without the controller (no rules pass, no closed-ticket check)."""
    try:
        triage_name = triage_name_for(ticket_name)
        if triage_name:
            frappe.db.set_value(
                names.TICKET_TRIAGE,
                triage_name,
                {"status": status, "error": error, "triaged_at": now_datetime()},
            )
    except Exception as e:
        logger.error(f"Could not record triage status for ticket {ticket_name}: {e}")


# Freeze deadline --------------------------------------------------------------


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
