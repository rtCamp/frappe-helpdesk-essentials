# Copyright (c) 2026, rtCamp and contributors
# For license information, please see license.txt

import re
from urllib.parse import urlparse

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import cint

# A request stuck longer than this ties up the shared worker for every other job.
MAX_REQUEST_TIMEOUT = 300


class HDXSettings(Document):
    # begin: auto-generated types
    # This code is auto-generated. Do not modify anything in this block.

    from typing import TYPE_CHECKING

    if TYPE_CHECKING:
        from frappe.types import DF

        ai_enabled: DF.Check
        api_key: DF.Password | None
        api_version: DF.Data | None
        auto_triage_on_create: DF.Check
        automations_enabled: DF.Check
        block_macros_while_pending: DF.Check
        endpoint: DF.Data | None
        extra_headers: DF.SmallText | None
        lock_timeout_minutes: DF.Int
        model: DF.Data | None
        prompt_template: DF.Code | None
        provider: DF.Literal["OpenAI-compatible", "Azure OpenAI"]
        request_timeout: DF.Int
        require_triage_before_triggers: DF.Check
    # end: auto-generated types

    def validate(self) -> None:
        from frappe_helpdesk_essentials.ai_triage.providers import TIMEOUT_SECONDS

        # A form or set_value can send the numbers as strings. An empty timeout is the default one, stored so the
        # page shows the value in use.
        self.request_timeout = cint(self.request_timeout) or TIMEOUT_SECONDS
        self.lock_timeout_minutes = cint(self.lock_timeout_minutes)
        for field in ("endpoint", "model", "api_version"):
            self.set(field, (self.get(field) or "").strip() or None)
        if self.ai_enabled and not (self.endpoint and self.model):
            frappe.throw(_("Set the AI provider's endpoint and model before switching AI triage on."))
        if self.lock_timeout_minutes and self.lock_timeout_minutes < 0:
            frappe.throw(_("Triage Timeout (Minutes) cannot be negative."))
        self.validate_provider()

    def validate_provider(self) -> None:
        """What would otherwise only show up as every ticket's triage failing."""
        from frappe_helpdesk_essentials.ai_triage.providers import parse_extra_headers

        if self.endpoint:
            url = urlparse(self.endpoint)
            if url.scheme not in ("http", "https") or not url.hostname:
                frappe.throw(_("The endpoint must be an http or https URL."))
        if not 0 < self.request_timeout <= MAX_REQUEST_TIMEOUT:
            frappe.throw(_("Request Timeout must be between 1 and {0} seconds.").format(MAX_REQUEST_TIMEOUT))
        if self.api_version and not re.fullmatch(r"[A-Za-z0-9.\-]+", self.api_version):
            frappe.throw(_("The API version may only contain letters, digits, dots and hyphens."))
        if self.model and not re.fullmatch(r"[^\s/?#]+(/[^\s/?#]+)*", self.model):
            frappe.throw(_("The model name cannot contain spaces, ? or #."))
        try:
            parse_extra_headers(self.extra_headers, "")
        except ValueError as e:
            # Already translated by parse_extra_headers.
            frappe.throw(str(e))
