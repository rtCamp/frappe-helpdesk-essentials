"""Stock Helpdesk list endpoints with the view filter registry (common.registry) applied.

Each wrapper resolves registered view keys, then hands everything else to stock unchanged, so the list,
its counts and ticket navigation keep stock's behaviour and query shape when nothing is registered.
"""

import frappe
from helpdesk.api import doc as stock_doc
from helpdesk.helpdesk.doctype.hd_ticket import api as stock_ticket_api

from frappe_helpdesk_extended.common.registry import resolve_view_filters, view_filterable_fields


# Stock Helpdesk's UI POSTs to the endpoint this overrides, so both verbs stay accepted.
@frappe.whitelist(methods=["GET", "POST"])
@frappe.read_only()
def get_list_data(
    doctype: str,
    filters: dict | list | None = None,
    default_filters: dict | None = None,
    order_by: str = "modified desc",
    page_length: int = 20,
    columns: list | None = None,
    rows: list | None = None,
    show_customer_portal_fields: bool = False,
    view: dict | None = None,
    is_default: bool = False,
) -> dict:
    filters = resolve_view_filters(doctype, frappe.parse_json(filters or "[]"))
    return stock_doc.get_list_data(
        doctype,
        filters=filters,
        default_filters=default_filters or {},
        order_by=order_by,
        page_length=page_length,
        columns=columns or [],
        rows=rows or [],
        show_customer_portal_fields=show_customer_portal_fields,
        view=view,
        is_default=is_default,
    )


# Stock Helpdesk's UI POSTs to the endpoint this overrides, so both verbs stay accepted.
@frappe.whitelist(methods=["GET", "POST"])
@frappe.read_only()
def get_filterable_fields(
    doctype: str,
    show_customer_portal_fields: bool = False,
    ignore_team_restrictions: bool = False,
) -> list[dict]:
    fields = list(
        stock_doc.get_filterable_fields(
            doctype,
            show_customer_portal_fields=show_customer_portal_fields,
            ignore_team_restrictions=ignore_team_restrictions,
        )
    )
    taken = {field.get("fieldname") for field in fields}
    for field in view_filterable_fields(doctype, show_customer_portal_fields=show_customer_portal_fields):
        if field.get("fieldname") in taken:
            frappe.logger("frappe_helpdesk_extended").warning(
                f"filterable field {field.get('fieldname')!r} for {doctype} is already offered; skipped"
            )
            continue
        taken.add(field.get("fieldname"))
        fields.append(field)
    return fields


# Stock Helpdesk's UI POSTs to the endpoint this overrides, so both verbs stay accepted.
@frappe.whitelist(methods=["GET", "POST"])
@frappe.read_only()
def get_navigation_tickets(ticket: str, current_view: str | None = None) -> list[str]:
    """Previous and next tickets within the current view, as stock, with registered view keys resolved."""
    filters = resolve_view_filters("HD Ticket", stock_ticket_api.get_navigation_filters(ticket, current_view))
    try:
        tickets = frappe.get_list(
            "HD Ticket",
            pluck="name",
            filters=filters,
            order_by=stock_ticket_api.get_navigation_order_by(current_view),
            limit=40,
        )
    except Exception as e:
        frappe.log_error(f"Error in get_navigation_tickets: {e!s}")
        return []
    return [ticket, *tickets]
