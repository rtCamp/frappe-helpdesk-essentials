# Copyright (c) 2026, rtCamp and contributors
# For license information, please see license.txt

from typing import Any

import frappe
from frappe.model.document import Document

from frappe_helpdesk_essentials.ai_triage.triage import clear_catalogue_cache


class HDXTriageSubIntent(Document):
    # begin: auto-generated types
    # This code is auto-generated. Do not modify anything in this block.

    from typing import TYPE_CHECKING

    if TYPE_CHECKING:
        from frappe.types import DF

        description: DF.SmallText | None
        enabled: DF.Check
        title: DF.Data
    # end: auto-generated types

    def autoname(self) -> None:
        # A record inserted with an explicit name keeps it; otherwise the title is the name.
        if not self.name:
            self.name = self.title

    def on_update(self) -> None:
        frappe.db.after_commit.add(clear_catalogue_cache)

    def on_trash(self) -> None:
        frappe.db.after_commit.add(clear_catalogue_cache)

    def after_rename(self, *args: Any, **kwargs: Any) -> None:
        frappe.db.after_commit.add(clear_catalogue_cache)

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
