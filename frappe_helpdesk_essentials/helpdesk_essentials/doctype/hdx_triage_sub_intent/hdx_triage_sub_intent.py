# Copyright (c) 2026, rtCamp and contributors
# For license information, please see license.txt

from frappe_helpdesk_essentials.ai_triage.triage import TitledCatalogueDocument


class HDXTriageSubIntent(TitledCatalogueDocument):
    # begin: auto-generated types
    # This code is auto-generated. Do not modify anything in this block.

    from typing import TYPE_CHECKING

    if TYPE_CHECKING:
        from frappe.types import DF

        description: DF.SmallText | None
        enabled: DF.Check
        title: DF.Data
    # end: auto-generated types
