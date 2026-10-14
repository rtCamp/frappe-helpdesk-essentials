# Copyright (c) 2026, rtCamp and contributors
# For license information, please see license.txt

import frappe
from frappe.model.document import Document

from frappe_helpdesk_extended.common.names import TRIGGER
from frappe_helpdesk_extended.rules.validation import validate_actions


class HDXTrigger(Document):
    def validate(self) -> None:
        validate_actions(self)

    def before_insert(self) -> None:
        if not self.trigger_order:
            last_in_category = frappe.get_all(
                TRIGGER,
                filters={"trigger_category": self.trigger_category},
                fields=["trigger_order"],
                order_by="trigger_order DESC",
                limit=1,
            )
            max_order = last_in_category[0].trigger_order if last_in_category else 0
            self.trigger_order = int(max_order or 0) + 1

    def on_change(self) -> None:
        # Triggers are cached per request (rules.triggers._load_enabled_triggers).
        frappe.local.hdx_trigger_list = None

    def on_trash(self) -> None:
        frappe.local.hdx_trigger_list = None

    @staticmethod
    def default_list_data() -> dict:
        columns = [
            {"label": "Trigger Name", "type": "Data", "key": "trigger_name", "width": "20rem"},
            {"label": "Last Modified", "type": "Datetime", "key": "modified", "width": "8rem"},
        ]
        return {"columns": columns}
