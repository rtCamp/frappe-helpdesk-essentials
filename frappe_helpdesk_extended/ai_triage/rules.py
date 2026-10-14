"""The "AI Triage" category for trigger and automation conditions and actions (registered while AI is on)."""

from typing import Any

import frappe
from frappe.model.document import Document
from pypika.queries import Table
from pypika.terms import Criterion

from frappe_helpdesk_extended.ai_triage import settings
from frappe_helpdesk_extended.ai_triage.fields import (
    READ_ONLY_FIELDS,
    SQL_FIELDS,
    SYSTEM_FIELDS,
    has_field,
    triage_fields,
)
from frappe_helpdesk_extended.common import names

CATEGORY = "AI Triage"
SQL_OPERATORS = {"==": "=", ">=": ">=", "<=": "<=", ">": ">", "<": "<"}


def get_conditions() -> list[dict]:
    if not settings.is_enabled():
        return []
    return [
        {
            "category": CATEGORY,
            "label": "AI Triage",
            "contexts": ("trigger", "automation"),
            "fields": "frappe_helpdesk_extended.ai_triage.rules.condition_fields",
            "evaluate": "frappe_helpdesk_extended.ai_triage.rules.evaluate",
            "sql": "frappe_helpdesk_extended.ai_triage.rules.sql",
        }
    ]


def get_actions() -> list[dict]:
    if not settings.is_enabled():
        return []
    return [
        {
            "category": CATEGORY,
            "label": "AI Triage",
            "contexts": ("trigger", "automation"),
            "fields": "frappe_helpdesk_extended.ai_triage.rules.action_fields",
            "validate": "frappe_helpdesk_extended.ai_triage.rules.validate_action",
            "apply": "frappe_helpdesk_extended.ai_triage.rules.apply_action",
        }
    ]


def condition_fields() -> list[dict]:
    return triage_fields(exclude=SYSTEM_FIELDS)


def action_fields() -> list[dict]:
    return triage_fields(exclude=READ_ONLY_FIELDS)


def evaluate(ticket: Document, field: str, operator: str, expected: Any, ctx: frappe._dict) -> bool:
    """A condition on the ticket's triage row; a ticket without one matches nothing."""
    from frappe_helpdesk_extended.rules.engine import compare

    if not has_field(field):
        return False
    row = frappe.db.get_value(names.TICKET_TRIAGE, {"ticket": str(ticket.name)}, ["name", field], as_dict=True)
    if not row:
        return False
    actual = "" if row[field] is None else str(row[field])
    return compare(actual, operator, expected, before_actual=None, doctype=names.TICKET_TRIAGE, fieldname=field)


def sql(field: str, operator: str, value: Any, Ticket: Table) -> Criterion | None:
    """Hourly runner pushdown: tickets whose triage row matches, as a subquery."""
    if field not in SQL_FIELDS or operator not in SQL_OPERATORS:
        return None
    Triage = frappe.qb.DocType(names.TICKET_TRIAGE)
    column = getattr(Triage, field)
    op = SQL_OPERATORS[operator]
    criterion = {
        "=": column == value,
        ">=": column >= value,
        "<=": column <= value,
        ">": column > value,
        "<": column < value,
    }[op]
    return Ticket.name.isin(frappe.qb.from_(Triage).select(Triage.ticket).where(criterion))


def validate_action(row: Document) -> None:
    field = row.get("sub_category")
    if field in READ_ONLY_FIELDS or not has_field(field):
        frappe.throw(frappe._("AI Triage field {0} cannot be set by a rule.").format(frappe.bold(field)))


def apply_action(ticket: Document, action: Document | frappe._dict, ctx: frappe._dict) -> None:
    """Set a triage field on the ticket's row, without its controller (no second rules pass)."""
    field = action.get("sub_category")
    if field in READ_ONLY_FIELDS or not has_field(field):
        return
    name = frappe.db.get_value(names.TICKET_TRIAGE, {"ticket": str(ticket.name)}, "name")
    if name:
        frappe.db.set_value(names.TICKET_TRIAGE, name, field, action.get("value"))
