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
from frappe.utils import add_to_date, get_datetime, now_datetime
from pypika.queries import Table

from frappe_helpdesk_extended.common import names, registry
from frappe_helpdesk_extended.rules.engine import (
    apply_actions,
    compare,
    eval_comment_condition,
    eval_communication_condition,
    eval_tags_condition,
    flush_pending,
)
from frappe_helpdesk_extended.rules.triggers import (
    _eval_assignee_condition,
    eval_registered_leaf,
    eval_requester_leaf,
    eval_status_order_condition,
)

BATCH_SIZE = 20
CLOSED = "Closed"

_HOURS_FIELD_MAP = {
    "_hours_since_created": "creation",
    "_hours_since_update": "modified",
    "_hours_since_requester_update": "last_customer_response",
    "_hours_since_assignee_update": "last_agent_response",
}


def _parse_status_hours_field(field: str) -> str | None:
    """Return the status name embedded in ``_hours_since_status_<status>`` or None."""
    m = re.match(r"_hours_since_status_(.+)", field, re.IGNORECASE)
    return m.group(1) if m else None


def _is_sentinel(value: Any) -> bool:
    return isinstance(value, str) and value.strip().startswith("(")


def _build_condition(cond: list, Ticket: Table) -> Criterion | None:
    """A query criterion for one condition, or None when it has to be checked in Python.

    Operator mapping for hours-since fields (delta = now - timestamp, in hours):

            delta >= N  ->  timestamp <= now - N   (ticket is old enough)
            delta >  N  ->  timestamp <  now - N   (strictly older)
            delta <= N  ->  timestamp >= now - N   (ticket is recent enough)
            delta <  N  ->  timestamp >  now - N   (strictly more recent)
            delta == N  ->  timestamp BETWEEN (now - N - 1h) AND (now - N)   (the hourly run's window)

    The inversion is intentional: a larger elapsed time corresponds to an older (smaller) timestamp.
    """
    if not isinstance(cond, list) or len(cond) != 4:
        return None
    cat, field, op, val = cond

    if cat == "Ticket":
        if field == "_assignee" and op in ("==", "!=") and isinstance(val, str) and not _is_sentinel(val):
            return _assignee_criterion(Ticket, op, val)

        if (field in _HOURS_FIELD_MAP or _parse_status_hours_field(field)) and op in (
            "==",
            ">=",
            "<=",
            ">",
            "<",
        ):
            try:
                hours_ago = float(val)
            except TypeError, ValueError:
                return None
            pivot = add_to_date(now_datetime(), hours=-hours_ago)

            status_name = _parse_status_hours_field(field)
            col = getattr(Ticket, names.STATUS_CHANGED_ON) if status_name else getattr(Ticket, _HOURS_FIELD_MAP[field])

            if op == ">=":
                time_crit = col <= pivot
            elif op == ">":
                time_crit = col < pivot
            elif op == "<=":
                time_crit = col >= pivot
            elif op == "<":
                time_crit = col > pivot
            else:  # ==: 1-hour window; the in-memory pass refines it
                lower = add_to_date(now_datetime(), hours=-(hours_ago + 1))
                time_crit = (col >= lower) & (col <= pivot)

            if status_name:
                return Criterion.all([Ticket.status == status_name, time_crit])
            return time_crit

        # Plain field equality
        if op == "==" and isinstance(val, str) and field and not field.startswith("_"):
            if frappe.get_meta("HD Ticket").has_field(field) or field in ("name", "creation", "modified"):
                return getattr(Ticket, field) == val
        return None

    if cat in ("Requester", "Current User"):
        return None

    entry = registry.rule_condition(cat)
    if entry and entry.get("sql"):
        return frappe.get_attr(entry["sql"])(field, op, val, Ticket)
    return None


def _assignee_criterion(Ticket: Table, op: str, user: str) -> Criterion:
    """Assignee conditions through Helpdesk's ToDo table (indexed); `_assign` is JSON text."""
    if not user:
        unassigned = Ticket._assign.isnull() | Ticket._assign.isin(["", "[]"])
        return unassigned if op == "==" else ~unassigned
    ToDo = DocType("ToDo")
    assigned = (
        frappe.qb.from_(ToDo)
        .select(ToDo.reference_name)
        .where(ToDo.reference_type == "HD Ticket")
        .where(ToDo.allocated_to == user)
        .where(ToDo.status == "Open")
    )
    return Ticket.name.isin(assigned) if op == "==" else Ticket.name.notin(assigned)


def execute() -> None:
    """Hourly job: run every enabled automation, unless automations are switched off in HDX Settings."""
    if not frappe.db.get_single_value(names.SETTINGS, "automations_enabled"):
        return

    Ticket = DocType("HD Ticket")

    for row in frappe.get_all(names.AUTOMATION, filters={"disabled": 0}, fields=["name"]):
        # Always fetch fresh — this is a cron and cached docs may be stale
        automation = frappe.get_doc(names.AUTOMATION, row.name)
        try:
            run_automation(automation, Ticket)
        except Exception:
            frappe.log_error(title=f"Automation '{automation.name}' failed", message=frappe.get_traceback())


def run_automation(automation: Document, Ticket: Table | None = None) -> None:
    Ticket = Ticket or DocType("HD Ticket")
    meet_all = parse_json(automation.meet_all) or []
    meet_any = parse_json(automation.meet_any) or []

    # Automations are flat: drop conjunction strings
    meet_all = [c for c in meet_all if not isinstance(c, str)]
    meet_any = [c for c in meet_any if not isinstance(c, str)]

    if not (meet_all or meet_any):
        frappe.log_error(
            title=f"Automation '{automation.name}': no conditions",
            message="meet_all and meet_any are both empty; skipping.",
        )
        return

    # ---- Split into SQL-pushable vs in-memory conditions --------------------
    all_built = [(c, _build_condition(c, Ticket)) for c in meet_all]
    any_built = [(c, _build_condition(c, Ticket)) for c in meet_any]
    meet_all_query = [crit for _c, crit in all_built if crit is not None]
    meet_all_mem = [c for c, crit in all_built if crit is None]
    meet_any_query = [crit for _c, crit in any_built if crit is not None]
    meet_any_mem = [c for c, crit in any_built if crit is None]

    # ---- SQL criteria --------------------------------------------------------
    # Closed tickets and tickets whose "created" pass is still owed are never candidates.
    sql_criteria = [
        Ticket.status != CLOSED,
        getattr(Ticket, names.CREATED_PASS_PENDING) == 0,
        *meet_all_query,
    ]
    # meet_any goes to SQL only when all of it can; otherwise the whole OR group is checked in Python.
    if meet_any_query and not meet_any_mem:
        sql_criteria.append(Criterion.any(meet_any_query))

    ticket_names = [
        r.name for r in frappe.qb.from_(Ticket).select(Ticket.name).where(Criterion.all(sql_criteria)).run(as_dict=True)
    ]
    if not ticket_names:
        return

    ordered_actions = sorted(automation.actions, key=lambda a: a.idx)

    for batch_start in range(0, len(ticket_names), BATCH_SIZE):
        for tname in ticket_names[batch_start : batch_start + BATCH_SIZE]:
            try:
                ticket = frappe.get_doc("HD Ticket", tname)
                match = all(_eval_leaf(ticket, cond) for cond in meet_all_mem)
                if match and meet_any_mem:
                    match = any(_eval_leaf(ticket, cond) for cond in meet_any)
                if match:
                    pending: dict = {}
                    apply_actions(ticket, automation, ordered_actions, True, pending=pending)
                    flush_pending(ticket, pending, source="automation", fired=[automation.name])
            except Exception:
                frappe.log_error(
                    title=f"Automation '{automation.name}': error processing ticket {tname}",
                    message=frappe.get_traceback(),
                )

        frappe.db.commit()  # nosemgrep


def _eval_leaf(ticket: Document, condition: list) -> bool:
    """Evaluate a single [category, field, operator, value] condition leaf (malformed leaves pass)."""
    if not isinstance(condition, list) or len(condition) != 4:
        return True

    category, field, operator, expected = condition

    if not field or not operator:
        return True

    if category == "Requester":
        return eval_requester_leaf(ticket, field, operator, expected)

    if category != "Ticket":
        return eval_registered_leaf(ticket, category, field, operator, expected)

    def _compare_hours(dt: datetime | str | None, hours: Any) -> bool:
        if not dt:
            return False
        try:
            delta = (now_datetime() - get_datetime(dt)).total_seconds() / 3600.0
        except Exception:
            return False
        try:
            threshold = float(hours)
        except ValueError, TypeError:
            return False
        return compare(str(delta), operator, str(threshold), before_actual=None)

    # Dynamic _hours_since_status_<status>
    status_name = _parse_status_hours_field(field)
    if status_name:
        ticket_status = ticket.get("status") or ""
        if ticket_status.lower() != status_name.lower():
            return False
        return _compare_hours(ticket.get(names.STATUS_CHANGED_ON), expected)

    if field == "_hours_since_created":
        opening_date = ticket.get("opening_date")
        opening_time = ticket.get("opening_time")
        dt = None
        if opening_date and opening_time:
            try:
                dt = get_datetime(f"{opening_date} {opening_time}")
            except Exception:
                dt = None
        if dt is None:
            dt = get_datetime(opening_date) if opening_date else ticket.get("creation")
        return _compare_hours(dt, expected)

    if field == "_hours_since_update":
        return _compare_hours(ticket.get("modified"), expected)

    if field == "_hours_since_requester_update":
        return _compare_hours(ticket.get("last_customer_response") or ticket.get("creation"), expected)

    if field == "_hours_since_assignee_update":
        return _compare_hours(ticket.get("last_agent_response") or ticket.get("creation"), expected)

    if field == "_assignee":
        if operator not in ("is", "==", "!="):
            return False
        return _eval_assignee_condition(ticket, operator, expected)

    if field == "_tags":
        return eval_tags_condition(ticket, operator, expected)

    if field == "_comment":
        return eval_comment_condition(ticket, expected)

    if field == "_communication":
        return eval_communication_condition(ticket, expected)

    if field == "status" and operator in ("<", ">", "<=", ">="):
        return eval_status_order_condition(ticket, operator, expected)

    actual = ticket.get(field)
    actual_str = str(actual) if actual is not None else ""
    return compare(actual_str, operator, expected, before_actual=None)
