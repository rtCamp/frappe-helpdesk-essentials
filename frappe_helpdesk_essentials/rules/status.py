"""The ticket timestamps the app maintains on status changes.

A status is "solved" when its HD Ticket Status category is Resolved and it is not Closed; "Closed" without an
earlier solve counts as closed directly, and then also as solved.
"""

from datetime import datetime

import frappe
from frappe.model.document import Document

from frappe_helpdesk_essentials.common import names

CLOSED = "Closed"
RESOLVED_CATEGORY = "Resolved"


def status_category(status: str | None) -> str | None:
    if not status:
        return None
    return frappe.get_cached_value("HD Ticket Status", status, "category")


def is_solved(status: str | None) -> bool:
    return bool(status) and status != CLOSED and status_category(status) == RESOLVED_CATEGORY


def status_change_values(new_status: str | None, solved_on: datetime | str | None, now: datetime) -> dict:
    """Fields to write when a ticket moves to `new_status` at `now`, given its current `hdx_solved_on`."""
    values = {names.STATUS_CHANGED_ON: now}
    category = status_category(new_status)
    if category:
        values["status_category"] = category
    if is_solved(new_status):
        values[names.SOLVED_ON] = now
    elif new_status == CLOSED and not solved_on:
        values[names.DIRECT_CLOSED_ON] = now
        values[names.SOLVED_ON] = now
    return values


# Kept by the app, never by whoever saves the ticket: read_only is not enforced on the server, and a customer
# setting the pending flag on their own ticket would keep it out of automations.
APP_KEPT_FIELDS = (names.STATUS_CHANGED_ON, names.SOLVED_ON, names.DIRECT_CLOSED_ON, names.CREATED_PASS_PENDING)


def before_validate(doc: Document, method: str | None = None) -> None:
    """HD Ticket before_validate: keep the app's own fields as stored, and stamp the status-change timestamps
    when the status is new or changed."""
    before = None if doc.is_new() else doc.get_doc_before_save()
    if before:
        for fieldname in APP_KEPT_FIELDS:
            doc.set(fieldname, before.get(fieldname))
    if not (doc.is_new() or doc.has_value_changed("status")):
        return
    values = status_change_values(doc.status, doc.get(names.SOLVED_ON), frappe.utils.now_datetime())
    values.pop("status_category", None)  # stock HD Ticket sets it itself on save
    doc.update(values)
