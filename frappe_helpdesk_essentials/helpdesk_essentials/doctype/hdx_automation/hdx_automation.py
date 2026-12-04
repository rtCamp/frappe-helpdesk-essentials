# Copyright (c) 2026, rtCamp and contributors
# For license information, please see license.txt

from frappe import _
from frappe.model.document import Document

from frappe_helpdesk_essentials.rules.validation import validate_actions, validate_conditions, validate_rule_can_run


class HDXAutomation(Document):
    def validate(self) -> None:
        validate_conditions(self, "automation")
        validate_actions(self)
        validate_rule_can_run(self, _("automation"))

    @staticmethod
    def default_list_data() -> dict:
        columns = [
            {"label": "Automation Name", "type": "Data", "key": "automation_name", "width": "20rem"},
            {"label": "Last Modified", "type": "Datetime", "key": "modified", "width": "8rem"},
        ]
        rows = ["automation_name", "modified"]
        return {"columns": columns, "rows": rows}
