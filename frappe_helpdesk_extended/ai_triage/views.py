"""View filters on the ticket's triage, under `_triage__<field>` (HD Ticket has its own status and priority)."""

import frappe

from frappe_helpdesk_extended.ai_triage import settings
from frappe_helpdesk_extended.ai_triage.fields import VIEW_FIELDS, VIEW_KEY_PREFIX
from frappe_helpdesk_extended.common import names


def filterable_fields(doctype: str, show_customer_portal_fields: bool = False) -> list[dict]:
    if doctype != "HD Ticket" or show_customer_portal_fields or not settings.is_enabled():
        return []
    meta = frappe.get_meta(names.TICKET_TRIAGE)
    out = []
    for fieldname in VIEW_FIELDS:
        df = meta.get_field(fieldname)
        label = df.label if df.label.startswith("AI ") else f"AI {df.label}"
        out.append(
            {
                "fieldname": f"{VIEW_KEY_PREFIX}{fieldname}",
                "fieldtype": df.fieldtype,
                "label": label,
                "options": df.options,
            }
        )
    return out


def filter_resolvers(doctype: str) -> list[dict]:
    if doctype != "HD Ticket" or not settings.is_enabled():
        return []
    return [
        {
            "keys": {f"{VIEW_KEY_PREFIX}{f}": f for f in VIEW_FIELDS},
            "source_doctype": names.TICKET_TRIAGE,
            "link_field": "ticket",
        }
    ]
