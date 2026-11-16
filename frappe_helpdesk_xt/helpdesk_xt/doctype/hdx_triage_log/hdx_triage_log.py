# Copyright (c) 2026, rtCamp and contributors
# For license information, please see license.txt

from frappe.model.document import Document


class HDXTriageLog(Document):
    """One AI triage run of a ticket. Written by the triage job; the ticket's hdx_* fields hold the result."""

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
