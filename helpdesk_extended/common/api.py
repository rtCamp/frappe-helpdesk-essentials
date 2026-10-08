"""Endpoints the agent UI shares across features: what the user may do, agent search, and document history."""

import json

import frappe
from helpdesk.utils import agent_only

from helpdesk_extended.common import names
from helpdesk_extended.common.permissions import is_manager

UI_DOCTYPES = (
	names.TRIGGER,
	names.TRIGGER_CATEGORY,
	names.AUTOMATION,
	names.MACRO,
	names.SETTINGS,
	"HD View",
	"HD Team",
)

SETTINGS_FLAGS = ("automations_enabled", "ai_enabled", "block_macros_while_pending")


@frappe.whitelist()
@frappe.read_only()
@agent_only
def get_ui_context() -> dict:
	"""Doctype permissions, roles and feature switches the agent UI gates its pages and buttons on."""
	perms = {ptype: [] for ptype in ("can_read", "can_write", "can_create", "can_delete")}
	for doctype in UI_DOCTYPES:
		for ptype in ("read", "write", "create", "delete"):
			if frappe.has_permission(doctype, ptype):
				perms[f"can_{ptype}"].append(doctype)

	settings = frappe.get_cached_doc(names.SETTINGS)
	return {
		**perms,
		"roles": frappe.get_roles(),
		"is_manager": is_manager(),
		**{flag: bool(settings.get(flag)) for flag in SETTINGS_FLAGS},
	}


@frappe.whitelist()
@frappe.read_only()
@agent_only
def get_agents(search: str = "", page_length: int = 100, page: int = 1):
	or_filters = None
	if search:
		or_filters = [
			["agent_name", "like", f"%{search}%"],
			["name", "like", f"%{search}%"],
		]

	page_length, page = int(page_length), max(1, int(page))
	agents = frappe.get_list(
		"HD Agent",
		fields=["name", "agent_name", "user_image"],
		filters={"is_active": 1},
		or_filters=or_filters,
		limit_start=(page - 1) * page_length,
		limit=page_length,
	)

	return [
		{
			"name": a.name,
			"email": a.name,
			"full_name": a.agent_name or a.name,
			"user_image": a.user_image,
		}
		for a in agents
	]


def _special_field_labels() -> dict[str, str]:
	from helpdesk_extended.rules.macros import SPECIAL_FIELD_LABELS

	return SPECIAL_FIELD_LABELS


def _summarize_row(table_name: str, row_data: dict) -> str:
	"""Build a human-readable summary from a child table row's data."""
	if table_name == "actions" and row_data:
		field = row_data.get("field") or row_data.get("category", "")
		value = row_data.get("value", "")
		label = _special_field_labels().get(field, field)
		return f"{label} = {value}" if value else label
	return ""


@frappe.whitelist()
@frappe.read_only()
def get_doc_history(
	doctype: str, docname: str | int, start: int = 0, page_length: int = 20, order_by: str = "creation desc"
):
	"""Return version history for a document.

	When called with only `doctype` and `docname` it returns a plain list. When pagination params
	(`start`/`page_length`/`order_by`) are supplied in the request, it returns a dict with `data` and
	`total` for paginated UI use.
	"""
	docname = str(docname)
	frappe.has_permission(doctype, "read", docname, throw=True)
	if order_by not in ("creation desc", "creation asc"):
		order_by = "creation desc"

	provided_pagination = any(
		k in (frappe.local.form_dict or {}) for k in ("start", "page_length", "order_by")
	)
	filters = {"ref_doctype": doctype, "docname": docname}

	if provided_pagination:
		try:
			page_length = int(page_length)
		except Exception:
			page_length = 20
		try:
			start = int(start)
		except Exception:
			start = 0
		page_length = max(1, min(page_length, 100))
		start = max(0, start)
		total_count = frappe.db.count("Version", filters)
	else:
		start, page_length = 0, 20

	# Read access to the document is what grants its history; Version itself is System Manager only.
	versions = frappe.get_all(
		"Version",
		filters=filters,
		fields=["name", "owner", "creation", "data"],
		order_by=order_by,
		limit_start=start,
		limit=page_length,
	)

	def _field_label(dt: str, fieldname: str) -> str:
		try:
			df = frappe.get_meta(dt).get_field(fieldname)
		except Exception:
			df = None
		if df and df.label:
			return df.label
		return _special_field_labels().get(fieldname, fieldname)

	history = []
	for v in versions:
		data = json.loads(v.data) if v.data else {}
		user_fullname = frappe.utils.get_fullname(v.owner)

		def entry(field, old_value, new_value, content, v=v, user_fullname=user_fullname):
			return {
				"name": v.name,
				"user": user_fullname,
				"field": field,
				"old_value": old_value,
				"new_value": new_value,
				"creation": v.creation,
				"content": content,
				"relatedActivities": [],
			}

		# Regular field changes
		for change in data.get("changed", []):
			field_label = _field_label(doctype, change[0])
			history.append(
				entry(
					field_label,
					change[1],
					change[2],
					f" changed {field_label} from {change[1]} to {change[2]}",
				)
			)

		# Child table rows added / removed: [table_name, {row_data}]
		for key, verb, preposition in (("added", "added", "to"), ("removed", "removed", "from")):
			for row in data.get(key, []):
				table_name = row[0] if len(row) > 0 else "row"
				row_data = row[1] if len(row) > 1 and isinstance(row[1], dict) else {}
				detail = _summarize_row(table_name, row_data)
				formatted_row = json.dumps(row_data, ensure_ascii=False, default=str) if row_data else ""
				shown = detail or formatted_row
				content = (
					f" {verb} action: {detail}" if detail else f" {verb} a row {preposition} {table_name}"
				)
				old_value, new_value = ("", shown) if key == "added" else (shown, "")
				history.append(entry(table_name, old_value, new_value, content))

		# Child table row field changes: [table_name, row_idx, row_name, {field: [old, new]}]
		for row_changed in data.get("row_changed", []):
			table_name = row_changed[0] if len(row_changed) > 0 else "row"
			field_changes = row_changed[3] if len(row_changed) > 3 else {}
			if not isinstance(field_changes, dict):
				continue
			for field, values in field_changes.items():
				old_val = values[0] if isinstance(values, list) and len(values) > 0 else ""
				new_val = values[1] if isinstance(values, list) and len(values) > 1 else ""
				field_label = _field_label(table_name, field)
				history.append(
					entry(
						f"{table_name}.{field_label}",
						old_val,
						new_val,
						f" changed {field_label} in {table_name} from {old_val} to {new_val}",
					)
				)

	if provided_pagination:
		return {"data": history, "total": total_count}
	return history
