"""Macros: triage fields under `_triage__<field>`, and the macro block while triage is pending."""

from typing import Any

import frappe
from frappe import _
from frappe.model.document import Document

from frappe_helpdesk_extended.ai_triage import settings
from frappe_helpdesk_extended.ai_triage.fields import READ_ONLY_FIELDS, VIEW_KEY_PREFIX, has_field, triage_fields
from frappe_helpdesk_extended.ai_triage.gate import validate_ticket_not_awaiting_triage
from frappe_helpdesk_extended.common import names

EXCLUDED_FIELDTYPES = {"Table", "Table MultiSelect", "Attach", "Attach Image", "JSON"}


def get_macro_fields() -> list[dict]:
    if not settings.is_enabled():
        return []
    return [
        {
            "prefix": VIEW_KEY_PREFIX,
            "fields": "frappe_helpdesk_extended.ai_triage.macros.fields",
            "read_only": READ_ONLY_FIELDS,
            "validate": "frappe_helpdesk_extended.ai_triage.macros.validate",
            "apply": "frappe_helpdesk_extended.ai_triage.macros.apply",
            "current_value": "frappe_helpdesk_extended.ai_triage.macros.current_value",
        }
    ]


def fields() -> list[dict]:
    return [f for f in triage_fields(exclude=READ_ONLY_FIELDS) if f["fieldtype"] not in EXCLUDED_FIELDTYPES]


def validate(fieldname: str, value: Any) -> None:
    if not has_field(fieldname) or fieldname in READ_ONLY_FIELDS:
        frappe.throw(_("Field {0} does not exist on AI triage.").format(frappe.bold(fieldname)))
    df = frappe.get_meta(names.TICKET_TRIAGE).get_field(fieldname)
    if df.fieldtype in EXCLUDED_FIELDTYPES:
        frappe.throw(_("{0} ({1}) cannot be edited.").format(frappe.bold(df.label or fieldname), df.fieldtype))


def apply(ticket: Document, updates: dict) -> None:
    """After the ticket save: write the fields on the triage row through its controller."""
    name = frappe.db.get_value(names.TICKET_TRIAGE, {"ticket": str(ticket.name)}, "name")
    if not name:
        frappe.throw(_("This ticket has not been triaged yet."))
    triage = frappe.get_doc(names.TICKET_TRIAGE, name)
    triage.update(updates)
    # apply_macro checked the ticket write permission; the triage row is system-owned.
    triage.flags.ignore_permissions = True
    triage.save()


def current_value(ticket: Document, fieldname: str) -> Any:
    return frappe.db.get_value(names.TICKET_TRIAGE, {"ticket": str(ticket.name)}, fieldname)


def before_apply(
    ticket: Document,
    *,
    macro: Document | None = None,
    field_updates: list[dict] | None = None,
    source: str = "macro",
) -> None:
    """Macros wait for triage like other agent writes (freeze), and, with `block_macros_while_pending`, while
    any triage of the ticket (e.g. a re-triage) is still Pending."""
    if not settings.is_enabled():
        return
    validate_ticket_not_awaiting_triage(
        ticket.name,
        message="AI triage is still running on this ticket. Please wait a moment before applying a macro.",
    )
    if settings.blocks_macros_while_pending() and (
        frappe.db.get_value(names.TICKET_TRIAGE, {"ticket": str(ticket.name)}, "status") == "Pending"
    ):
        frappe.throw(
            _("AI triage is still running on this ticket. Please wait a moment before applying a macro."),
            frappe.ValidationError,
        )
