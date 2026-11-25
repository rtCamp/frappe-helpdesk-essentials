# Copyright (c) 2026, rtCamp and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import cint

from frappe_helpdesk_essentials.common.names import TRIGGER
from frappe_helpdesk_essentials.rules.validation import validate_actions, validate_conditions, validate_rule_can_run


class HDXTrigger(Document):
    def validate(self) -> None:
        validate_conditions(self, "trigger")
        validate_actions(self)
        validate_rule_can_run(self, _("trigger"))

    def before_insert(self) -> None:
        if not self.trigger_order:
            last_in_category = frappe.get_all(
                TRIGGER,
                filters={"trigger_category": self.trigger_category},
                fields=["trigger_order"],
                order_by="trigger_order DESC",
                limit=1,
            )
            self.trigger_order = cint(last_in_category[0].trigger_order if last_in_category else 0) + 1

    def on_change(self) -> None:
        # Clear the per-request trigger cache (rules.triggers._load_enabled_triggers).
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
