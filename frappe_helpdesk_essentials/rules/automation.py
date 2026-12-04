"""Automations: rules the hourly job runs against open tickets.

Each automation selects candidate tickets in SQL from the conditions that can be pushed down (indexed
columns), then checks the rest in Python and applies its actions ticket by ticket, committing per batch.
Automations are flat condition lists (no groups); `and` / `or` strings in them are ignored.
"""

import re
from datetime import datetime
from typing import Any

import frappe
from frappe import parse_json
from frappe.model.document import Document
from frappe.query_builder import Criterion, DocType
from frappe.utils import add_to_date, cint, get_datetime, now_datetime
from pypika.queries import Table

from frappe_helpdesk_essentials.common import names
from frappe_helpdesk_essentials.rules.engine import (
    apply_actions,
    compare,
    eval_comment_condition,
    eval_communication_condition,
    eval_tags_condition,
    flush_pending,
)
from frappe_helpdesk_essentials.rules.status import CLOSED
from frappe_helpdesk_essentials.rules.triggers import (
    eval_assignee_condition,
    eval_requester_leaf,
    eval_status_order_condition,
)
from frappe_helpdesk_essentials.rules.validation import is_ticket_condition_field

# Tickets per commit: kept small, as a batch's tickets stay locked against agents' saves until it commits.
BATCH_SIZE = 20
AUTOMATION_SAVEPOINT = "hdx_automation_ticket"

_HOURS_FIELD_MAP = {
    "_hours_since_created": "creation",
    "_hours_since_update": "modified",
    "_hours_since_requester_update": "last_customer_response",
    "_hours_since_assignee_update": "last_agent_response",
}


def _parse_status_hours_field(field: str) -> str | None:
    """The HD Ticket Status named in `_hours_since_status_<status>`, or None.

    The editor puts the status in the key as a slug, with every character other than a letter, digit or
    underscore made an underscore ("On Hold" becomes `On_Hold`); the status it stands for is the one with that
    slug. A key holding the name itself also works.
    """
    match = re.match(r"_hours_since_status_(.+)", field, re.IGNORECASE)
    if not match:
        return None
    wanted = match.group(1)
    statuses = frappe.get_all("HD Ticket Status", pluck="name")
    for status in statuses:
        if status == wanted or status_slug(status) == wanted:
            return status
    return next((status for status in statuses if status_slug(status).lower() == wanted.lower()), wanted)


def status_slug(status: str) -> str:
    """As the condition editor writes it (fetchStatusFields.ts)."""
    return re.sub(r"[^a-zA-Z0-9_]", "_", status)


def _is_sentinel(value: Any) -> bool:
    """Whether the value is a sentinel such as `(requester)`, which resolves per ticket and cannot go to SQL."""
    return isinstance(value, str) and value.strip().startswith("(")


def _build_condition(cond: list, Ticket: Table) -> Criterion | None:
    """A query criterion for one condition, or None when it has to be checked in Python.

    Hours-since conditions compare elapsed time (now - timestamp) with N hours, so the comparison flips on
    the timestamp: `>= N` becomes `timestamp <= now - N`, `< N` becomes `timestamp > now - N`, and so
    on. `== N` becomes the hourly run's window, `now - N - 1h <= timestamp <= now - N`.
    """
    if not isinstance(cond, list) or len(cond) != 4:
        return None
    category, field, operator, value = cond
    if category != "Ticket":
        return None

    if field == "_assignee" and operator in ("==", "!=") and isinstance(value, str) and not _is_sentinel(value):
        return _assignee_criterion(Ticket, operator, value)

    status_name = _parse_status_hours_field(field)
    if (field in _HOURS_FIELD_MAP or status_name) and operator in ("==", ">=", "<=", ">", "<"):
        try:
            hours_ago = float(value)
        except TypeError, ValueError:
            return None
        pivot = add_to_date(now_datetime(), hours=-hours_ago)
        column = getattr(Ticket, names.STATUS_CHANGED_ON if status_name else _HOURS_FIELD_MAP[field])

        if operator == ">=":
            time_criterion = column <= pivot
        elif operator == ">":
            time_criterion = column < pivot
        elif operator == "<=":
            time_criterion = column >= pivot
        elif operator == "<":
            time_criterion = column > pivot
        else:
            # The hour that ends N hours ago; _eval_leaf uses the same window.
            lower = add_to_date(now_datetime(), hours=-(hours_ago + 1))
            time_criterion = (column >= lower) & (column <= pivot)

        if status_name:
            return Criterion.all([Ticket.status == status_name, time_criterion])
        return time_criterion

    if operator == "==" and isinstance(value, str) and field and not field.startswith("_"):
        df = frappe.get_meta("HD Ticket").get_field(field)
        if df and df.fieldtype == "Check":
            # The editor stores Yes / No; the column holds 1 / 0, and 'Yes' = 1 would be false in SQL.
            return getattr(Ticket, field) == (1 if value.strip().lower() in ("yes", "1") else 0)
        if df or field in ("name", "creation", "modified"):
            return getattr(Ticket, field) == value
    return None


def _assignee_criterion(Ticket: Table, operator: str, user: str) -> Criterion:
    """An assignee condition as a query on Frappe's ToDo table, which is indexed; `_assign` is JSON text."""
    if not user:
        unassigned = Ticket._assign.isnull() | Ticket._assign.isin(["", "[]"])
        return unassigned if operator == "==" else ~unassigned
    ToDo = DocType("ToDo")
    assigned = (
        frappe.qb.from_(ToDo)
        .select(ToDo.reference_name)
        .where(ToDo.reference_type == "HD Ticket")
        .where(ToDo.allocated_to == user)
        .where(ToDo.status == "Open")
    )
    return Ticket.name.isin(assigned) if operator == "==" else Ticket.name.notin(assigned)


def execute() -> None:
    """Hourly job: run every enabled automation, unless automations are switched off in HDX Settings."""
    if not frappe.db.get_single_value(names.SETTINGS, "automations_enabled"):
        return

    for row in frappe.get_all(names.AUTOMATION, filters={"disabled": 0}, fields=["name"]):
        # Not the cached doc: it may be stale in a long-running worker.
        automation = frappe.get_doc(names.AUTOMATION, row.name)
        try:
            run_automation(automation)
        except Exception:
            frappe.log_error(title=f"Automation '{automation.name}' failed", message=frappe.get_traceback())


def run_automation(automation: Document) -> None:
    Ticket = DocType("HD Ticket")
    # Automations are flat, so conjunction strings are dropped.
    meet_all = [cond for cond in parse_json(automation.meet_all) or [] if not isinstance(cond, str)]
    meet_any = [cond for cond in parse_json(automation.meet_any) or [] if not isinstance(cond, str)]

    if not (meet_all or meet_any):
        frappe.log_error(
            title=f"Automation '{automation.name}': no conditions",
            message="meet_all and meet_any are both empty; skipping.",
        )
        return

    all_built = [(cond, _build_condition(cond, Ticket)) for cond in meet_all]
    any_built = [(cond, _build_condition(cond, Ticket)) for cond in meet_any]
    meet_all_query = [criterion for _cond, criterion in all_built if criterion is not None]
    meet_any_query = [criterion for _cond, criterion in any_built if criterion is not None]
    meet_any_mem = [cond for cond, criterion in any_built if criterion is None]

    # Closed tickets and tickets whose "created" pass is still owed are never candidates.
    sql_criteria = [
        Ticket.status != CLOSED,
        getattr(Ticket, names.CREATED_PASS_PENDING) == 0,
        *meet_all_query,
    ]
    # meet_any goes to SQL only when all of it can; otherwise the whole OR group is checked in Python.
    if meet_any_query and not meet_any_mem:
        sql_criteria.append(Criterion.any(meet_any_query))

    ticket_names = _candidates(Ticket, sql_criteria)
    if not ticket_names:
        return

    for batch_start in range(0, len(ticket_names), BATCH_SIZE):
        for ticket_name in ticket_names[batch_start : batch_start + BATCH_SIZE]:
            # One savepoint per ticket: a failure undoes only that ticket's writes, not the batch's.
            frappe.db.savepoint(AUTOMATION_SAVEPOINT)
            try:
                # The candidate query read a snapshot; an agent may have changed the ticket since. The locked
                # read is current and holds off other writers until the batch commits, so every condition is
                # checked again on it.
                ticket = frappe.get_doc("HD Ticket", ticket_name, for_update=True)
                if _still_a_candidate(ticket) and _matches(ticket, meet_all, meet_any):
                    pending: dict = {}
                    apply_actions(ticket, automation, automation.actions, True, pending=pending)
                    flush_pending(ticket, pending)
            except Exception:
                frappe.db.rollback(save_point=AUTOMATION_SAVEPOINT)
                frappe.log_error(
                    title=f"Automation '{automation.name}': error processing ticket",
                    message=f"Ticket {ticket_name}\n\n{frappe.get_traceback()}",
                    reference_doctype="HD Ticket",
                    reference_name=ticket_name,
                )

        # Scheduler job: commit per batch, so its row locks are released and a later failure keeps the batches
        # already done.
        frappe.db.commit()  # nosemgrep


def _candidates(Ticket: Table, sql_criteria: list) -> list[str]:
    rows = frappe.qb.from_(Ticket).select(Ticket.name).where(Criterion.all(sql_criteria)).run(as_dict=True)
    return [row.name for row in rows]


def _still_a_candidate(ticket: Document) -> bool:
    return ticket.status != CLOSED and not cint(ticket.get(names.CREATED_PASS_PENDING))


def _matches(ticket: Document, meet_all: list, meet_any: list) -> bool:
    if not all(_eval_leaf(ticket, cond) for cond in meet_all):
        return False
    return not meet_any or any(_eval_leaf(ticket, cond) for cond in meet_any)


def _eval_leaf(ticket: Document, condition: list) -> bool:
    """Evaluate a single [category, field, operator, value] condition leaf; a malformed one matches nothing."""
    if not isinstance(condition, list) or len(condition) != 4:
        return False

    category, field, operator, expected = condition

    if not field or not operator:
        return False

    if category == "Requester":
        return eval_requester_leaf(ticket, field, operator, expected)

    if category != "Ticket":
        return False

    def _compare_hours(timestamp: datetime | str | None, hours: Any) -> bool:
        if not timestamp:
            return False
        try:
            elapsed_hours = (now_datetime() - get_datetime(timestamp)).total_seconds() / 3600.0
        except ValueError, TypeError, OverflowError:
            return False
        try:
            threshold = float(hours)
        except ValueError, TypeError:
            return False
        if operator == "==":
            # Same one-hour window as the SQL criterion: the hour that ends `threshold` hours ago.
            return threshold <= elapsed_hours <= threshold + 1
        return compare(str(elapsed_hours), operator, str(threshold))

    status_name = _parse_status_hours_field(field)
    if status_name:
        ticket_status = ticket.get("status") or ""
        if ticket_status.lower() != status_name.lower():
            return False
        return _compare_hours(ticket.get(names.STATUS_CHANGED_ON), expected)

    if field == "_hours_since_created":
        # `creation`, not `opening_date`: the SQL criterion uses the same column.
        return _compare_hours(ticket.get("creation"), expected)

    if field == "_hours_since_update":
        return _compare_hours(ticket.get("modified"), expected)

    if field == "_hours_since_requester_update":
        return _compare_hours(ticket.get("last_customer_response") or ticket.get("creation"), expected)

    if field == "_hours_since_assignee_update":
        return _compare_hours(ticket.get("last_agent_response") or ticket.get("creation"), expected)

    if field == "_assignee":
        if operator not in ("is", "==", "!="):
            return False
        return eval_assignee_condition(ticket, operator, expected)

    if field == "_tags":
        return eval_tags_condition(ticket, operator, expected)

    if field == "_comment":
        return eval_comment_condition(ticket, expected)

    if field == "_communication":
        return eval_communication_condition(ticket, expected)

    if field == "status" and operator in ("<", ">", "<=", ">="):
        return eval_status_order_condition(ticket, operator, expected)

    if not is_ticket_condition_field(field, "automation"):
        return False

    actual = ticket.get(field)
    actual_str = str(actual) if actual is not None else ""
    return compare(actual_str, operator, expected, doctype="HD Ticket", fieldname=field)
