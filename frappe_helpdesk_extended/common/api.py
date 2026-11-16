"""Endpoints the agent UI shares across features: what the user may do, agent search, and document history."""

import json
from typing import Any

import frappe
from frappe import _
from frappe.core.doctype.docfield.docfield import DocField
from frappe.model.document import Document
from frappe.utils import cint, get_url_to_list
from helpdesk.utils import agent_only

from frappe_helpdesk_extended.common import names
from frappe_helpdesk_extended.common.permissions import is_agent, is_manager

UI_DOCTYPES = (
    names.TRIGGER,
    names.TRIGGER_CATEGORY,
    names.AUTOMATION,
    names.MACRO,
    names.SETTINGS,
    names.TRIAGE_INTENT,
    names.TRIAGE_SUB_INTENT,
    names.TRIAGE_SENTIMENT,
    "HD View",
    "HD Team",
)

# Doctypes whose history and form meta the agent UI shows.
HISTORY_DOCTYPES = frozenset(
    {
        names.SETTINGS,
        names.TRIGGER,
        names.AUTOMATION,
        names.MACRO,
        names.TRIAGE_INTENT,
        names.TRIAGE_SUB_INTENT,
        names.TRIAGE_SENTIMENT,
    }
)
MAX_AGENT_PAGE_LENGTH = 100

SETTINGS_FLAGS = ("automations_enabled", "ai_enabled", "block_macros_while_pending")


@frappe.whitelist(methods=["GET"])
@frappe.read_only()
@agent_only
def get_ui_context() -> dict:
    """Permissions, roles and feature switches the agent UI gates its pages and buttons on.

    Also lists the HD Ticket fields that macros and rule actions may not set, so the editors can hide them.
    """
    from frappe_helpdesk_extended.helpdesk_extended.doctype.hdx_macro.hdx_macro import SENSITIVE_MACRO_FIELDS
    from frappe_helpdesk_extended.rules.engine import TICKET_MUTATION_DENYLIST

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
        "protected_fields": {
            "macro": sorted({*SENSITIVE_MACRO_FIELDS, "customer"}),
            "rule": sorted(TICKET_MUTATION_DENYLIST),
        },
    }


@frappe.whitelist(methods=["GET"])
@frappe.read_only()
@agent_only
def get_agents(search: str = "", page_length: int = 100, page: int = 1) -> list[dict]:
    """Active agents matching `search` by name or email, one page at a time."""
    or_filters = None
    if search:
        or_filters = [
            ["agent_name", "like", f"%{search}%"],
            ["name", "like", f"%{search}%"],
        ]

    page_length = min(max(1, cint(page_length)), MAX_AGENT_PAGE_LENGTH)
    page = max(1, cint(page))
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
            "name": agent.name,
            "email": agent.name,
            "full_name": agent.agent_name or agent.name,
            "user_image": agent.user_image,
        }
        for agent in agents
    ]


def _special_field_labels() -> dict[str, str]:
    from frappe_helpdesk_extended.rules.macros import SPECIAL_FIELD_LABELS

    return SPECIAL_FIELD_LABELS


def _summarize_row(table_name: str, row_data: dict) -> str:
    """A readable summary of an added or removed action row, or "" for other tables."""
    if table_name == "actions" and row_data:
        field = row_data.get("field") or row_data.get("category", "")
        value = row_data.get("value", "")
        label = _special_field_labels().get(field, field)
        return f"{label} = {value}" if value else label
    return ""


def _field_label(doctype: str, fieldname: str) -> str:
    try:
        field = frappe.get_meta(doctype).get_field(fieldname)
    except Exception:
        field = None
    if field and field.label:
        return field.label
    return _special_field_labels().get(fieldname, fieldname)


def _history_entry(
    version: frappe._dict, user_fullname: str, field: str, old_value: Any, new_value: Any, content: str
) -> dict:
    return {
        "name": version.name,
        "user": user_fullname,
        "field": field,
        "old_value": old_value,
        "new_value": new_value,
        "creation": version.creation,
        "content": content,
        "relatedActivities": [],
    }


@frappe.whitelist(methods=["GET"])
@frappe.read_only()
def get_doc_history(
    doctype: str, docname: str | int, start: int = 0, page_length: int = 20, order_by: str = "creation desc"
) -> list[dict] | dict:
    """A document's version history as a list of change entries.

    When the request carries `start`, `page_length` or `order_by`, the result is paginated and returned as
    `{"data": [...], "total": n}` instead.
    """
    _ensure_history_doctype(doctype)
    docname = str(docname)
    frappe.has_permission(doctype, "read", docname, throw=True)
    if order_by not in ("creation desc", "creation asc"):
        order_by = "creation desc"

    form_dict = frappe.local.form_dict or {}
    provided_pagination = any(key in form_dict for key in ("start", "page_length", "order_by"))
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

    # Only fields the user may read: a field at a higher permission level (a provider's endpoint or headers on
    # HDX Settings) must not come back through its history.
    meta = frappe.get_meta(doctype)
    readable = set(meta.get_permitted_fieldnames(user=frappe.session.user))
    levels = set(meta.get_permlevel_access("read", user=frappe.session.user)) if meta.get_permissions() else {0}
    readable |= {df.fieldname for df in meta.get_table_fields() if df.permlevel in levels}
    history = []
    for version in versions:
        data = json.loads(version.data) if version.data else {}
        user_fullname = frappe.utils.get_fullname(version.owner)

        for change in data.get("changed", []):
            fieldname, old_value, new_value = change[0], change[1], change[2]
            if fieldname not in readable:
                continue
            field_label = _field_label(doctype, fieldname)
            history.append(
                _history_entry(
                    version,
                    user_fullname,
                    field_label,
                    old_value,
                    new_value,
                    f" changed {field_label} from {old_value} to {new_value}",
                )
            )

        # Added and removed child rows are stored as [table_name, row_data].
        for key, verb, preposition in (("added", "added", "to"), ("removed", "removed", "from")):
            for row in data.get(key, []):
                table_name = row[0] if len(row) > 0 else "row"
                if table_name not in readable:
                    continue
                row_data = row[1] if len(row) > 1 and isinstance(row[1], dict) else {}
                detail = _summarize_row(table_name, row_data)
                formatted_row = json.dumps(row_data, ensure_ascii=False, default=str) if row_data else ""
                shown = detail or formatted_row
                content = f" {verb} action: {detail}" if detail else f" {verb} a row {preposition} {table_name}"
                old_value, new_value = ("", shown) if key == "added" else (shown, "")
                history.append(_history_entry(version, user_fullname, table_name, old_value, new_value, content))

        # Changed child rows are stored as [table_name, row_idx, row_name, {field: [old, new]}].
        for row_changed in data.get("row_changed", []):
            table_name = row_changed[0] if len(row_changed) > 0 else "row"
            if table_name not in readable:
                continue
            field_changes = row_changed[3] if len(row_changed) > 3 else {}
            if not isinstance(field_changes, dict):
                continue
            for field, values in field_changes.items():
                old_value = values[0] if isinstance(values, list) and len(values) > 0 else ""
                new_value = values[1] if isinstance(values, list) and len(values) > 1 else ""
                field_label = _field_label(table_name, field)
                history.append(
                    _history_entry(
                        version,
                        user_fullname,
                        f"{table_name}.{field_label}",
                        old_value,
                        new_value,
                        f" changed {field_label} in {table_name} from {old_value} to {new_value}",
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
    for child_field in child_meta.fields:
        is_link = child_field.fieldtype == "Link" and child_field.options
        entry = {
            "label": child_field.label,
            "fieldname": child_field.fieldname,
            "fieldtype": child_field.fieldtype,
            "depends_on": getattr(child_field, "depends_on", None),
            "description": getattr(child_field, "description", ""),
            "options": getattr(child_field, "options", None),
            "reqd": getattr(child_field, "reqd", 0),
            "default": getattr(child_field, "default", None),
            "read_only": getattr(child_field, "read_only", 0),
            "hidden": getattr(child_field, "hidden", 0),
            "in_list_view": getattr(child_field, "in_list_view", None),
            "link_filters": getattr(child_field, "link_filters", None),
            "fetch_from": getattr(child_field, "fetch_from", None),
            "parentfield": field.fieldname,
            "link": {"doctype": child_field.options} if is_link else None,
            "title_field": None,
        }
        if child_field.fieldtype in ("Attach Image", "Attach"):
            entry["make_attachment_public"] = getattr(child_field, "make_attachment_public", 0)
        if is_link:
            linked_meta = frappe.get_meta(child_field.options)
            if linked_meta.title_field and linked_meta.show_title_field_in_link:
                entry["title_field"] = linked_meta.title_field
                link_title_map[child_field.fieldname] = (child_field.options, linked_meta.title_field)
        child_fields.append(entry)

    titles = {}
    for fieldname, (linked_doctype, title_field) in link_title_map.items():
        values = {row.get(fieldname) for row in rows or [] if row.get(fieldname)}
        if values:
            found = frappe.get_all(linked_doctype, {"name": ["in", list(values)]}, ["name", title_field])
            titles[fieldname] = {linked.name: linked.get(title_field) for linked in found}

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
                    f"{fieldname}_title_value": titles.get(fieldname, {}).get(row.get(fieldname)) or ""
                    for fieldname in link_title_map
                    if row.get(fieldname)
                },
            }
            for row in rows or []
        ],
    }


@frappe.whitelist(methods=["GET"])
@frappe.read_only()
def get_doc_with_meta(doctype: str, docname: str | int | None = None) -> dict:
    """A document's permitted fields with their values and field meta, grouped by tab.

    Without `docname` this describes a new document, or the single record of a single doctype.
    """
    _ensure_history_doctype(doctype)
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
    # The name lets a page that loads documents one after another tell which one a response is for.
    return {"name": doc.name, "tabs": tabs}


@frappe.whitelist(methods=["GET"])
@frappe.read_only()
def get_link_titles(doctype: str, names: list[str] | str) -> dict[str, str]:
    """Map each name to its title, permission-checked; names without a readable title are left out."""
    _ensure_agent()
    if isinstance(names, str):
        names = frappe.parse_json(names)
    names = [str(name) for name in names or [] if name]
    if not names:
        return {}
    title_field = frappe.get_meta(doctype).title_field
    if not title_field or title_field == "name":
        return {}
    rows = frappe.get_list(doctype, {"name": ["in", names]}, ["name", title_field], limit=len(names))
    return {row["name"]: row[title_field] for row in rows if row.get(title_field)}


def _ensure_history_doctype(doctype: str) -> None:
    _ensure_agent()
    if doctype not in HISTORY_DOCTYPES:
        frappe.throw(_("{0} is not available here.").format(doctype), frappe.PermissionError)


def _ensure_agent() -> None:
    if not is_agent():
        frappe.throw(_("Only agents can do this."), frappe.PermissionError)
