"""Which HDX Ticket Triage fields rules, macros and views may use."""

from collections.abc import Container

import frappe

from frappe_helpdesk_extended.common import names

LAYOUT_FIELDTYPES = {"Section Break", "Column Break", "Tab Break", "HTML", "Heading", "Button", "Fold"}

# Bookkeeping of the triage job: never a condition.
SYSTEM_FIELDS = frozenset({"ticket", "model", "triaged_at", "tokens_in", "tokens_out", "raw_response", "error"})

# Never set by a rule action, a macro or a sidebar edit.
READ_ONLY_FIELDS = SYSTEM_FIELDS | {
    "status",
    "confidence_intent",
    "confidence_sentiment",
    "confidence_language",
}

# Conditions the hourly runner can push into SQL.
SQL_FIELDS = frozenset(
    {
        "status",
        "intent",
        "sub_intent",
        "sentiment",
        "priority",
        "confidence_intent",
        "confidence_sentiment",
        "language",
    }
)

# Offered as view filters (as `_triage__<field>`).
VIEW_FIELDS = ("status", "intent", "sub_intent", "sentiment", "language", "priority", "summary")
VIEW_KEY_PREFIX = "_triage__"


def triage_fields(exclude: Container[str] = frozenset()) -> list[dict]:
    return [
        {"fieldname": df.fieldname, "label": df.label, "fieldtype": df.fieldtype, "options": df.options}
        for df in frappe.get_meta(names.TICKET_TRIAGE).fields
        if df.fieldtype not in LAYOUT_FIELDTYPES and df.fieldname not in exclude
    ]


def has_field(fieldname: str) -> bool:
    return frappe.get_meta(names.TICKET_TRIAGE).has_field(fieldname)
