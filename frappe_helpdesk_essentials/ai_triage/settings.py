"""AI triage settings, read from HDX Settings."""

import frappe
from frappe.utils import cint

from frappe_helpdesk_essentials.common import names
from frappe_helpdesk_essentials.helpdesk_essentials.doctype.hdx_settings.hdx_settings import HDXSettings


def _settings() -> HDXSettings:
    return frappe.get_cached_doc(names.SETTINGS)


def is_enabled() -> bool:
    return bool(_settings().ai_enabled)


def get_triage_settings() -> HDXSettings | None:
    """HDX Settings when AI triage is on, else None."""
    settings = _settings()
    return settings if settings.ai_enabled else None


def is_auto_triage_armed() -> bool:
    """True when new tickets are triaged on creation."""
    settings = _settings()
    return bool(settings.ai_enabled and settings.auto_triage_on_create)


def is_gate_armed() -> bool:
    """True when a new ticket's "created" trigger pass waits for its triage.

    A lock timeout of 0 means no wait, so the pass runs at creation as it would without AI triage.
    """
    settings = _settings()
    return bool(is_auto_triage_armed() and settings.require_triage_before_triggers and lock_timeout_minutes() > 0)


def lock_timeout_minutes() -> int:
    """Minutes after creation when the agent freeze lifts even if triage has not settled. 0 means no freeze."""
    return cint(_settings().lock_timeout_minutes)


def blocks_macros_while_pending() -> bool:
    settings = _settings()
    return bool(settings.ai_enabled and settings.block_macros_while_pending)
