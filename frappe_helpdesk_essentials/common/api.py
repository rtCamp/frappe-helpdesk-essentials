"""Endpoints the agent UI shares across features: what the user may do, agent search and document history."""

import json
from typing import Any

import frappe
from frappe import _
from helpdesk.utils import agent_only

from frappe_helpdesk_essentials.common import names
from frappe_helpdesk_essentials.common.permissions import is_agent

UI_DOCTYPES = (
    names.TRIGGER,
    names.TRIGGER_CATEGORY,
    names.AUTOMATION,
    names.MACRO,
    names.SETTINGS,
    names.TRIAGE_INTENT,
    names.TRIAGE_SUB_INTENT,
    names.TRIAGE_SENTIMENT,
)

# Doctypes whose history the agent UI shows.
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
# The history panel shows a document's latest versions.
HISTORY_VERSION_LIMIT = 20


@frappe.whitelist(methods=["GET"])
@frappe.read_only()
@agent_only
def get_ui_context() -> dict:
    """The permissions and roles the agent UI gates its pages and buttons on, and whether AI triage is on.

    Also lists the HD Ticket fields that macros and rule actions may not set, so the editors can hide them.
    """
    from frappe_helpdesk_essentials.helpdesk_essentials.doctype.hdx_macro.hdx_macro import SENSITIVE_MACRO_FIELDS
    from frappe_helpdesk_essentials.rules.engine import TICKET_MUTATION_DENYLIST

    perms = {ptype: [] for ptype in ("can_read", "can_write", "can_create", "can_delete")}
    for doctype in UI_DOCTYPES:
        for ptype in ("read", "write", "create", "delete"):
            if frappe.has_permission(doctype, ptype):
                perms[f"can_{ptype}"].append(doctype)

    return {
        **perms,
        "roles": frappe.get_roles(),
        "ai_enabled": bool(frappe.get_cached_doc(names.SETTINGS).ai_enabled),
        "protected_fields": {
            # A macro cannot set the customer either; the macro validator refuses it apart from that set.
            "macro": sorted({*SENSITIVE_MACRO_FIELDS, "customer"}),
            "rule": sorted(TICKET_MUTATION_DENYLIST),
        },
    }


def _special_field_label(field: str) -> str:
    from frappe_helpdesk_essentials.rules.macros import special_field_label

    return special_field_label(field)


def _summarize_row(table_name: str, row_data: dict) -> str:
    """A readable summary of an added or removed action row, or "" for other tables."""
    if table_name == "actions" and row_data:
        field = row_data.get("field") or row_data.get("category", "")
        value = row_data.get("value", "")
        label = _special_field_label(field)
        return f"{label} = {value}" if value else label
    return ""


def _field_label(doctype: str, fieldname: str) -> str:
    field = frappe.get_meta(doctype).get_field(fieldname)
    if field and field.label:
        return field.label
    return _special_field_label(fieldname)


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
    }


@frappe.whitelist(methods=["GET"])
@frappe.read_only()
def get_doc_history(doctype: str, docname: str | int) -> list[dict]:
    """The change entries of a document's latest versions, newest first."""
    _ensure_history_doctype(doctype)
    docname = str(docname)
    frappe.has_permission(doctype, "read", docname, throw=True)

    # Read access to the document is what grants its history; Version itself is System Manager only.
    versions = frappe.get_all(
        "Version",
        filters={"ref_doctype": doctype, "docname": docname},
        fields=["name", "owner", "creation", "data"],
        order_by="creation desc",
        limit=HISTORY_VERSION_LIMIT,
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
                    " " + _("changed {0} from {1} to {2}").format(field_label, old_value, new_value),
                )
            )

        # Added and removed child rows are stored as [table_name, row_data].
        for key in ("added", "removed"):
            for row in data.get(key, []):
                table_name = row[0] if len(row) > 0 else "row"
                if table_name not in readable:
                    continue
                row_data = row[1] if len(row) > 1 and isinstance(row[1], dict) else {}
                detail = _summarize_row(table_name, row_data)
                formatted_row = json.dumps(row_data, ensure_ascii=False, default=str) if row_data else ""
                shown = detail or formatted_row
                if key == "added":
                    old_value, new_value = "", shown
                    content = (
                        _("added action: {0}").format(detail) if detail else _("added a row to {0}").format(table_name)
                    )
                else:
                    old_value, new_value = shown, ""
                    content = (
                        _("removed action: {0}").format(detail)
                        if detail
                        else _("removed a row from {0}").format(table_name)
                    )
                history.append(_history_entry(version, user_fullname, table_name, old_value, new_value, " " + content))

        # Changed child rows are stored as [table_name, row_idx, row_name, [[field, old, new], ...]].
        for table_name, _idx, _row_name, field_changes in data.get("row_changed", []):
            if table_name not in readable:
                continue
            child_doctype = meta.get_field(table_name).options
            for field, old_value, new_value in field_changes:
                field_label = _field_label(child_doctype, field)
                history.append(
                    _history_entry(
                        version,
                        user_fullname,
                        f"{table_name}.{field_label}",
                        old_value,
                        new_value,
                        " "
                        + _("changed {0} in {1} from {2} to {3}").format(field_label, table_name, old_value, new_value),
                    )
                )

    return history


def _ensure_history_doctype(doctype: str) -> None:
    if not is_agent():
        frappe.throw(_("Only agents can do this."), frappe.PermissionError)
    if doctype not in HISTORY_DOCTYPES:
        frappe.throw(_("{0} is not available here.").format(doctype), frappe.PermissionError)
