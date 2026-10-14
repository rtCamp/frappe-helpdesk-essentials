# Copyright (c) 2026, rtCamp and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document

from frappe_helpdesk_extended.common import rules_bridge


class HDXTicketTriage(Document):
    # begin: auto-generated types
    # This code is auto-generated. Do not modify anything in this block.

    from typing import TYPE_CHECKING

    if TYPE_CHECKING:
        from frappe.types import DF

        confidence_intent: DF.Float
        confidence_language: DF.Float
        confidence_sentiment: DF.Float
        error: DF.SmallText | None
        intent: DF.Link | None
        language: DF.Data | None
        model: DF.Data | None
        priority: DF.Data | None
        raw_response: DF.JSON | None
        sentiment: DF.Link | None
        status: DF.Literal["Pending", "Completed", "Failed"]
        sub_intent: DF.Link | None
        summary: DF.SmallText | None
        ticket: DF.Link
        tokens_in: DF.Int
        tokens_out: DF.Int
        triaged_at: DF.Datetime | None
    # end: auto-generated types

    def validate(self) -> None:
        if frappe.db.get_value("HD Ticket", str(self.ticket), "status") == "Closed":
            frappe.throw(_("Cannot triage a closed ticket. Please reopen the ticket before triaging."))

    def after_insert(self) -> None:
        self._run_updated_pass()

    def on_update(self) -> None:
        self._run_updated_pass()

    def _run_updated_pass(self) -> None:
        """Triage fields changed: run the ticket's "updated" trigger pass, unless its held "created" pass must
        run first (the triage job releases that one)."""
        if rules_bridge.is_created_pass_pending(self.ticket):
            return
        rules_bridge.run_updated_pass(self.ticket)
