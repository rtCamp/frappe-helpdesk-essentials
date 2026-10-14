"""Endpoints the agent UI shares across features: what the user may do, agent search, and document history."""

import json
from typing import Any

import frappe
from frappe.core.doctype.docfield.docfield import DocField
from frappe.model.document import Document
from frappe.utils import get_url_to_list
from helpdesk.utils import agent_only

from frappe_helpdesk_extended.common import names
from frappe_helpdesk_extended.common.permissions import is_manager

UI_DOCTYPES = (
    names.TRIGGER,
    names.TRIGGER_CATEGORY,
    names.AUTOMATION,
    names.MACRO,
    names.SETTINGS,
    names.TICKET_TRIAGE,
    names.TRIAGE_INTENT,
    names.TRIAGE_SUB_INTENT,
    names.TRIAGE_SENTIMENT,
    "HD View",
    "HD Team",
)

SETTINGS_FLAGS = ("automations_enabled", "ai_enabled", "block_macros_while_pending")


@frappe.whitelist(methods=["GET"])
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


@frappe.whitelist(methods=["GET"])
@frappe.read_only()
@agent_only
def get_agents(search: str = "", page_length: int = 100, page: int = 1) -> list[dict]:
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
    from frappe_helpdesk_extended.rules.macros import SPECIAL_FIELD_LABELS

    return SPECIAL_FIELD_LABELS


def _summarize_row(table_name: str, row_data: dict) -> str:
    """Build a human-readable summary from a child table row's data."""
    if table_name == "actions" and row_data:
        field = row_data.get("field") or row_data.get("category", "")
        value = row_data.get("value", "")
        label = _special_field_labels().get(field, field)
        return f"{label} = {value}" if value else label
    return ""


@frappe.whitelist(methods=["GET"])
@frappe.read_only()
def get_doc_history(
    doctype: str, docname: str | int, start: int = 0, page_length: int = 20, order_by: str = "creation desc"
) -> list[dict] | dict:
    """Return version history for a document.

    When called with only `doctype` and `docname` it returns a plain list. When pagination params
    (`start`/`page_length`/`order_by`) are supplied in the request, it returns a dict with `data` and
    `total` for paginated UI use.
    """
    docname = str(docname)
    frappe.has_permission(doctype, "read", docname, throw=True)
    if order_by not in ("creation desc", "creation asc"):
        order_by = "creation desc"

    provided_pagination = any(k in (frappe.local.form_dict or {}) for k in ("start", "page_length", "order_by"))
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

        def entry(
            field: str,
            old_value: Any,
            new_value: Any,
            content: str,
            v: frappe._dict = v,
            user_fullname: str = user_fullname,
        ) -> dict:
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
                content = f" {verb} action: {detail}" if detail else f" {verb} a row {preposition} {table_name}"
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


def _field_info(field: DocField, doc: Document) -> dict:
    value = doc.get(field.fieldname)
    info = {
        "label": field.label,
        "fieldname": field.fieldname,
        "fieldtype": field.fieldtype,
        "description": getattr(field, "description", ""),
        "value": value,
        "creation": doc.creation,
        "modified": doc.modified,
        "options": getattr(field, "options", None),
        "reqd": getattr(field, "reqd", 0),
        "default": getattr(field, "default", None),
        "read_only": getattr(field, "read_only", 0),
        "hidden": getattr(field, "hidden", 0),
        "precision": getattr(field, "precision", None),
        "in_list_view": getattr(field, "in_list_view", 0),
        "depends_on": getattr(field, "depends_on", None),
        "fetch_from": getattr(field, "fetch_from", None),
        "collapsible": getattr(field, "collapsible", None),
    }
    if field.fieldtype in ("Attach Image", "Attach"):
        info["make_attachment_public"] = getattr(field, "make_attachment_public", 0)
    if field.fieldtype == "Link" and value:
        link = {
            "doctype": field.options,
            "name": value,
            "route": get_url_to_list(field.options) + f"/{value}",
        }
        linked_meta = frappe.get_meta(field.options)
        if linked_meta.title_field and linked_meta.show_title_field_in_link:
            title = frappe.db.get_value(field.options, value, linked_meta.title_field)
            if title:
                link["title_field_value"] = title
        info["link"] = link
    if field.fieldtype in ("Table", "Table MultiSelect"):
        info.update(_child_table_info(field, value))
    return info


def _child_table_info(field: DocField, rows: list[Document] | None) -> dict:
    child_meta = frappe.get_meta(field.options)
    child_fields, link_title_map = [], {}
    for f in child_meta.fields:
        entry = {
            "label": f.label,
            "fieldname": f.fieldname,
            "fieldtype": f.fieldtype,
            "depends_on": getattr(f, "depends_on", None),
            "description": getattr(f, "description", ""),
            "options": getattr(f, "options", None),
            "reqd": getattr(f, "reqd", 0),
            "default": getattr(f, "default", None),
            "read_only": getattr(f, "read_only", 0),
            "hidden": getattr(f, "hidden", 0),
            "in_list_view": getattr(f, "in_list_view", None),
            "link_filters": getattr(f, "link_filters", None),
            "fetch_from": getattr(f, "fetch_from", None),
            "parentfield": field.fieldname,
            "link": {"doctype": f.options} if f.fieldtype == "Link" and f.options else None,
            "title_field": None,
        }
        if f.fieldtype in ("Attach Image", "Attach"):
            entry["make_attachment_public"] = getattr(f, "make_attachment_public", 0)
        if f.fieldtype == "Link" and f.options:
            linked_meta = frappe.get_meta(f.options)
            if linked_meta.title_field and linked_meta.show_title_field_in_link:
                entry["title_field"] = linked_meta.title_field
                link_title_map[f.fieldname] = (f.options, linked_meta.title_field)
        child_fields.append(entry)

    titles = {}
    for fieldname, (linked_doctype, title_field) in link_title_map.items():
        values = {row.get(fieldname) for row in rows or [] if row.get(fieldname)}
        if values:
            found = frappe.get_all(linked_doctype, {"name": ["in", list(values)]}, ["name", title_field])
            titles[fieldname] = {t.name: t.get(title_field) for t in found}

    return {
        "child_meta": child_fields,
        "value": [
            {
                **row.as_dict(),
                "parenttype": row.parenttype,
                "parent": row.parent,
                "parentfield": row.parentfield,
                "idx": row.idx,
                **{
                    f"{fn}_title_value": titles.get(fn, {}).get(row.get(fn)) or ""
                    for fn in link_title_map
                    if row.get(fn)
                },
            }
            for row in rows or []
        ],
    }


@frappe.whitelist(methods=["GET"])
@frappe.read_only()
def get_doc_with_meta(doctype: str, docname: str | int | None = None) -> dict[str, dict[str, list[dict]]]:
    """A document's permitted fields with their values and field meta, grouped by tab (a new doc without
    `docname`; the single for a single doctype)."""
    if docname:
        frappe.has_permission(doctype, "read", docname, throw=True)
        doc = frappe.get_doc(doctype, docname)
    else:
        frappe.has_permission(doctype, "read", throw=True)
        doc = frappe.get_doc(doctype) if frappe.get_meta(doctype).issingle else frappe.new_doc(doctype)

    permitted = doc.meta.get_permitted_fieldnames()
    tabs, current_tab = {}, "Details"
    for field in doc.meta.fields:
        if field.fieldtype == "Tab Break":
            current_tab = field.label
            if current_tab != "Connections":
                tabs[current_tab] = []
            continue
        if current_tab == "Connections":
            continue
        if (
            field.fieldtype not in ("Section Break", "Column Break", "Table", "Table MultiSelect")
            and field.fieldname not in permitted
        ):
            continue
        tabs.setdefault(current_tab, []).append(_field_info(field, doc))
    return {"tabs": tabs}


@frappe.whitelist(methods=["GET"])
@frappe.read_only()
def get_link_titles(doctype: str, names: list[str] | str) -> dict[str, str]:
    """Map each name to its title, permission-checked; names without a readable title are left out."""
    if isinstance(names, str):
        names = frappe.parse_json(names)
    names = [str(n) for n in names or [] if n]
    if not names:
        return {}
    title_field = frappe.get_meta(doctype).title_field
    if not title_field or title_field == "name":
        return {}
    rows = frappe.get_list(doctype, {"name": ["in", names]}, ["name", title_field], limit=len(names))
    return {row["name"]: row[title_field] for row in rows if row.get(title_field)}
