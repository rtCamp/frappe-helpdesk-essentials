# Copyright (c) 2026, rtCamp and contributors
# For license information, please see license.txt

import frappe
from frappe.model.document import Document

from frappe_helpdesk_extended.common.names import TRIGGER_CATEGORY


class HDXTriggerCategory(Document):
    def before_insert(self) -> None:
        if not self.category_order:
            last_category = frappe.get_all(
                TRIGGER_CATEGORY,
                fields=["category_order"],
                order_by="category_order DESC",
                limit=1,
            )
            max_order = last_category[0].category_order if last_category else 0
            self.category_order = int(max_order or 0) + 1

    def on_change(self) -> None:
        frappe.local.hdx_trigger_list = None
