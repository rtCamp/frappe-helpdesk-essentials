# Copyright (c) 2026, rtCamp and contributors
# For license information, please see license.txt

import frappe
from frappe.model.document import Document

from helpdesk_extended.ai_triage.triage import clear_catalogue_cache


class HDXTriageSentiment(Document):
	# begin: auto-generated types
	# This code is auto-generated. Do not modify anything in this block.

	from typing import TYPE_CHECKING

	if TYPE_CHECKING:
		from frappe.types import DF

		icon: DF.Data | None
	# end: auto-generated types

	def on_update(self):
		frappe.db.after_commit.add(clear_catalogue_cache)

	def on_trash(self):
		frappe.db.after_commit.add(clear_catalogue_cache)

	def after_rename(self, *args, **kwargs):
		frappe.db.after_commit.add(clear_catalogue_cache)

	@staticmethod
	def default_list_data():
		return {
			"columns": [
				{"label": "Name", "type": "Data", "key": "name", "width": "14rem"},
				{"label": "Icon", "type": "Data", "key": "icon", "width": "8rem"},
			],
			"rows": ["name", "icon"],
		}
