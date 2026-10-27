# Copyright (c) 2026, rtCamp and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document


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
        if self.ai_enabled and not (self.endpoint and self.model):
            frappe.throw(_("Set the AI provider's endpoint and model before switching AI triage on."))
        if self.lock_timeout_minutes and self.lock_timeout_minutes < 0:
            frappe.throw(_("The triage wait cannot be negative."))
