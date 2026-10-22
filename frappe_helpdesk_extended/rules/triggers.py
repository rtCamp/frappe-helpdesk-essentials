"""Triggers: rules that run during a ticket's save, and the document events that start them.

A run evaluates every enabled trigger, in category order then trigger order, against the ticket. Triggers
fire at most once per run; a run repeats (up to 20 passes) while a pass fired something, so a value written
by one trigger can satisfy another. Writes are flushed once at the end (engine.flush_pending).

Events: the ticket's first Communication starts the "created" pass (unless an app holds it back through
`hdx_defer_created_pass`); later saves, replies, comments, tag changes and assignment changes start
"updated" passes.
"""

import json
from collections.abc import Iterator
from contextlib import contextmanager
from typing import Any

import frappe
from frappe import parse_json
from frappe.model.document import Document

from frappe_helpdesk_extended.common import names, registry
from frappe_helpdesk_extended.common.local import local
from frappe_helpdesk_extended.common.rules_bridge import claim_created_pass
from frappe_helpdesk_extended.rules.engine import (
    apply_actions,
    compare,
    eval_comment_condition,
    eval_communication_condition,
    eval_tags_condition,
    evaluate_conditions,
    flush_pending,
    parse_assignees,
    resolve_user_sentinel,
    user_email,
)

MAX_PASSES = 20

trigger_logger = frappe.logger("hdx-rules", max_size=5_000_000)


def is_processing(ticket_name: str | int) -> bool:
    """Whether a trigger run is in flight for this ticket in this request."""
    return str(ticket_name) in local("hdx_rules_processing", set)


def _was_inserted_in_this_request(ticket_name: str | int) -> bool:
    return str(ticket_name) in local("hdx_inserted_tickets", set)


@contextmanager
def single_trigger_run(ticket_name: str | int) -> Iterator[None]:
    """Hold the ticket's "updated" passes while the block runs, then run triggers once against the result.

    A request that makes several writes (field save, assignment, tags, a reply or comment) would otherwise run
    triggers at the first write and skip the rest. Inside the block those passes are only noted; on a clean
    exit one pass runs with the ticket as the block left it, compared with the ticket as it entered, and with
    the reply or comment the block added. On an error nothing runs. Nested blocks join the outer one.
    """
    key = str(ticket_name)
    batches = local("hdx_trigger_batches", dict)
    if key in batches:
        yield
        return
    batches[key] = frappe._dict(before=frappe.get_doc("HD Ticket", key), noted=False, communication=None, comment=None)
    try:
        yield
    except BaseException:
        batches.pop(key, None)
        raise
    batch = batches.pop(key)
    if not batch.noted:
        return
    local("hdx_processed_triggers", set).discard(f"{key}:updated")
    process_triggers(
        frappe.get_doc("HD Ticket", key),
        event="updated",
        before_doc=batch.before,
        communication=batch.communication,
        comment=batch.comment,
    )


def note_ticket_update(ticket_name: str | int) -> None:
    """Inside single_trigger_run: make sure the closing run happens, for writes that start no pass of their own
    (e.g. a tag removed with frappe.db.delete)."""
    _note_batched_pass(ticket_name, None, None)


def _note_batched_pass(ticket_name: str | int, communication: Document | None, comment: Document | None) -> bool:
    """Inside single_trigger_run: note the pass (and its reply or comment) for the closing run instead."""
    batch = local("hdx_trigger_batches", dict).get(str(ticket_name))
    if batch is None:
        return False
    batch.noted = True
    batch.communication = communication or batch.communication
    batch.comment = comment or batch.comment
    return True


def _load_enabled_triggers() -> list[frappe._dict]:
    """Enabled triggers with their action rows, in run order; loaded once per request.

    Each row is a ``frappe._dict`` with ``name``, ``meet_all`` / ``meet_any`` and ``actions`` (rows ordered
    by ``idx``). Order: category ``category_order``, then ``trigger_order``.
    """
    cache = getattr(frappe.local, "hdx_trigger_list", None)
    if cache is not None:
        return cache

    triggers = frappe.get_all(
        names.TRIGGER,
        filters={"disabled": 0, "docstatus": ("<", 2)},
        fields=["name", "trigger_category", "trigger_order", "meet_all", "meet_any"],
    )

    if not triggers:
        frappe.local.hdx_trigger_list = triggers
        return triggers

    # Resolve category ordering in a single bulk fetch; missing categories sort last.
    category_names = {t.trigger_category for t in triggers if t.trigger_category}
    category_order: dict = {}
    if category_names:
        category_order = {
            row.name: row.category_order
            for row in frappe.get_all(
                names.TRIGGER_CATEGORY,
                filters={"name": ("in", list(category_names))},
                fields=["name", "category_order"],
            )
        }

    triggers.sort(
        key=lambda t: (
            category_order.get(t.trigger_category, 999999) or 999999,
            t.trigger_order or 0,
        )
    )

    # Bulk fetch child action rows for every parent in one query, then group in Python.
    action_rows = frappe.get_all(
        names.TRIGGER_ACTION,
        filters={
            "parent": ("in", [t.name for t in triggers]),
            "parenttype": names.TRIGGER,
            "parentfield": "actions",
        },
        fields=["name", "parent", "idx", "category", "sub_category", "value", "subject", "message"],
        order_by="parent asc, idx asc",
    )

    actions_by_parent: dict[str, list] = {}
    for row in action_rows:
        actions_by_parent.setdefault(row.parent, []).append(row)

    for trigger in triggers:
        trigger.actions = actions_by_parent.get(trigger.name, [])

    frappe.local.hdx_trigger_list = triggers
    return triggers


def process_triggers(
    doc: Document,
    event: str,
    before_doc: Document | frappe._dict | None = None,
    comment: Document | None = None,
    communication: Document | None = None,
) -> None:
    """Run all enabled triggers against the ticket for the given event."""
    processing = local("hdx_rules_processing", set)
    if str(doc.name) in processing:
        trigger_logger.debug("Ticket %s | event=%s | skipped: trigger run already in-flight", doc.name, event)
        return

    if event == "updated" and _note_batched_pass(doc.name, communication, comment):
        trigger_logger.debug("Ticket %s | event=%s | held for the single run", doc.name, event)
        return

    if event != "created" and before_doc is None:
        before_doc = doc.get_doc_before_save() or frappe._dict(doc.as_dict())

    # Request-scoped (ticket, event) dedupe: sequential calls in one request (e.g. a comment and the save
    # that follows it) would otherwise repeat the same work.
    processed = local("hdx_processed_triggers", set)
    key = f"{doc.name}:{event}"
    if key in processed:
        trigger_logger.debug("Ticket %s | event=%s | skipped: already processed in this request", doc.name, event)
        return
    processed.add(key)

    trigger_logger.info(
        "Ticket %s | status=%s | event=%s | communication=%s | comment=%s | started",
        doc.name,
        doc.status,
        event,
        communication.name if communication else None,
        comment.name if comment else None,
    )

    processing.add(str(doc.name))
    frappe.flags.hdx_in_rules = True
    try:
        triggers = _load_enabled_triggers()

        fired: list[str] = []
        pending: dict = {}

        for _pass in range(MAX_PASSES):
            fired_this_pass = False
            for trigger in triggers:
                if trigger.name in fired:
                    continue
                if _trigger_matches(
                    doc,
                    trigger,
                    event=event,
                    before_doc=before_doc,
                    comment=comment,
                    communication=communication,
                ):
                    trigger_logger.info("Ticket %s | event=%s | trigger fired: %s", doc.name, event, trigger.name)
                    ordered_actions = sorted(trigger.actions, key=lambda a: a.idx)
                    apply_actions(doc, trigger, ordered_actions, pending=pending)
                    fired.append(trigger.name)
                    fired_this_pass = True
            if not fired_this_pass:
                break

        trigger_logger.info("Ticket %s | event=%s | done — %d trigger(s) fired", doc.name, event, len(fired))

        flush_pending(doc, pending, source="trigger", event=event, fired=fired)

        if fired:
            frappe.publish_realtime(
                "helpdesk:ticket-update",
                {"ticket_id": doc.name},
                doctype="HD Ticket",
                docname=doc.name,
                after_commit=True,
            )
    except Exception:
        trigger_logger.error(
            "Ticket %s | event=%s | error during trigger processing: %s",
            doc.name,
            event,
            frappe.get_traceback(),
        )
    finally:
        processing.discard(str(doc.name))
        if not processing:
            frappe.flags.hdx_in_rules = False


def _trigger_matches(
    ticket: Document,
    trigger: frappe._dict,
    event: str = "updated",
    before_doc: Document | frappe._dict | None = None,
    comment: Document | None = None,
    communication: Document | None = None,
) -> bool:
    """Return True when the ticket satisfies the trigger's condition sets."""
    meet_all = parse_json(trigger.meet_all)
    meet_any = parse_json(trigger.meet_any)

    if not meet_all and not meet_any:
        return False

    if not trigger.actions:
        return False

    if meet_all and not evaluate_conditions(
        ticket,
        meet_all,
        event=event,
        before_doc=before_doc,
        default_conjunction="and",
        comment=comment,
        communication=communication,
        leaf_evaluator=_eval_leaf,
    ):
        return False

    if meet_any and not evaluate_conditions(
        ticket,
        meet_any,
        event=event,
        before_doc=before_doc,
        default_conjunction="or",
        comment=comment,
        communication=communication,
        leaf_evaluator=_eval_leaf,
    ):
        return False

    return True


def _eval_leaf(
    ticket: Document,
    condition: list,
    event: str = "updated",
    before_doc: Document | frappe._dict | None = None,
    comment: Document | None = None,
    communication: Document | None = None,
) -> bool:
    """Evaluate a single [category, field, operator, value] condition leaf."""
    if len(condition) != 4:
        return False

    category, field, operator, expected = condition

    if (not field or not operator) and category != "Current User":
        return False

    # Route by category
    if category == "Requester":
        return eval_requester_leaf(ticket, field, operator, expected)

    if category not in ("Ticket", "Current User"):
        return eval_registered_leaf(ticket, category, field, operator, expected, event=event, before_doc=before_doc)

    # "Ticket" category (or "Current User" which also runs against session context)
    if field == "_ticket_event":
        return operator == "is" and str(expected).lower() == event.lower()

    if category == "Current User":
        actual = frappe.session.user
        token = str(expected).strip().lower()

        if token in ("(agent)", "(end-user)"):
            # Guests and unauthenticated users are never agents.
            if not actual or actual == "Guest":
                user_is_agent = False
            else:
                user_is_agent = bool(frappe.db.exists("HD Agent", {"user": actual, "is_active": 1}))

            user_matches_sentinel = user_is_agent if token == "(agent)" else not user_is_agent

            if operator == "==":
                return user_matches_sentinel
            if operator == "!=":
                return not user_matches_sentinel
            # Any other operator against a role sentinel is not meaningful.
            return False

        # Plain email / non-sentinel value — fall through to normal comparison.
        return compare(actual, operator, expected)

    if field == "_assignee":
        return _eval_assignee_condition(ticket, operator, expected, before_doc=before_doc)

    if field == "_tags":
        return eval_tags_condition(ticket, operator, expected)

    if field == "_comment":
        return eval_comment_condition(ticket, expected, comment=comment)

    if field == "_comment_text":
        return _eval_comment_text_condition(ticket, operator, expected, comment)

    if field == "_communication":
        return eval_communication_condition(ticket, expected, communication=communication)

    if field == "_communication_text":
        return _eval_communication_text_condition(ticket, operator, expected, communication)

    if field == "status" and operator in ("<", ">", "<=", ">="):
        return eval_status_order_condition(ticket, operator, expected)

    if field == "_ticket_received_on":
        return _eval_received_on_condition(ticket, operator, expected)

    if field == "_communication_received_on":
        return _eval_received_on_condition(ticket, operator, expected, latest_comm=True, communication=communication)

    actual = ticket.get(field)
    actual_str = str(actual) if actual is not None else ""

    before_actual: str | None = None
    if before_doc is not None:
        raw_before = before_doc.get(field)
        before_actual = str(raw_before) if raw_before is not None else ""

    return compare(
        actual_str,
        operator,
        expected,
        before_actual=before_actual,
        doctype="HD Ticket",
        fieldname=field,
    )


def eval_registered_leaf(
    ticket: Document,
    category: str,
    field: str,
    operator: str,
    expected: Any,
    event: str | None = None,
    before_doc: Document | frappe._dict | None = None,
) -> bool:
    """A condition in a category another app registered (`hdx_rule_conditions`); unknown ones are False."""
    entry = registry.rule_condition(category)
    if not entry:
        return False
    return bool(
        frappe.get_attr(entry["evaluate"])(
            ticket, field, operator, expected, frappe._dict(event=event, before_doc=before_doc)
        )
    )


def _eval_received_on_condition(
    ticket: Document,
    operator: str,
    expected: Any,
    latest_comm: bool = False,
    communication: Document | frappe._dict | None = None,
) -> bool:
    if latest_comm and not communication:
        return False
    if not latest_comm and ticket.via_customer_portal is True:
        return False

    if not latest_comm:
        communication = frappe.get_all(
            "Communication",
            filters={
                "reference_doctype": "HD Ticket",
                "reference_name": ticket.name,
                "sent_or_received": "Received",
            },
            fields=["name", "recipients", "sent_or_received"],
            order_by="creation asc",
            limit=1,
        )
        if communication:
            communication = communication[0]

    if not communication:
        return False
    if communication.sent_or_received != "Received":
        return False

    recipients = communication.get("recipients", None)

    if not recipients or recipients == "":
        return False

    return compare(
        recipients,
        operator,
        expected,
        doctype="Communication",
        fieldname="recipients",
    )


def eval_requester_leaf(ticket: Document, field: str, operator: str, expected: Any) -> bool:
    """Evaluate a condition against the ticket's HD Customer, or with a ``contact.`` prefix its Contact.

    False when the ticket has no such record. Only simple comparison operators are supported (no
    changed/not_changed variants: requester records have no before_doc context).
    """
    from frappe_helpdesk_extended.rules.engine import CONTACT_PREFIX

    if field.startswith(CONTACT_PREFIX):
        doctype, record, fieldname = "Contact", ticket.get("contact"), field[len(CONTACT_PREFIX) :]
    else:
        doctype, record, fieldname = "HD Customer", ticket.get("customer"), field
    if not record:
        return False

    actual = frappe.db.get_value(doctype, record, fieldname)
    actual_str = str(actual) if actual is not None else ""
    return compare(actual_str, operator, expected, doctype=doctype, fieldname=fieldname)


def eval_status_order_condition(ticket: Document, operator: str, expected: str) -> bool:
    """Compare ticket status ordering using the order field from HD Ticket Status.

    Supports <, <=, >, >= by looking up the ordinal position of each status.
    """

    def get_order(status_name: str) -> int:
        if not status_name:
            return 0
        order = frappe.get_cached_value("HD Ticket Status", status_name, "order")
        try:
            return int(order) if order is not None else 0
        except ValueError, TypeError:
            return 0

    actual_order = get_order(ticket.get("status") or "")
    expected_order = get_order(str(expected))

    if operator == "<":
        return actual_order < expected_order
    if operator == ">":
        return actual_order > expected_order
    if operator == "<=":
        return actual_order <= expected_order
    if operator == ">=":
        return actual_order >= expected_order
    return False


def _eval_comment_text_condition(ticket: Document, operator: str, expected: Any, comment: Document | None) -> bool:
    """Evaluate a condition against the comment that triggered the event."""
    if not comment:
        return False

    actual = comment.content or ""
    if operator in ("like", "not like"):
        return compare(actual, operator, expected, doctype="HD Ticket Comment", fieldname="content")

    return False


def _eval_communication_text_condition(
    ticket: Document, operator: str, expected: Any, communication: Document | None
) -> bool:
    """Evaluate a condition against the public communication that triggered the event."""
    if not communication:
        return False

    actual = communication.content or ""
    if operator in ("like", "not like"):
        return compare(actual, operator, expected, doctype="Communication", fieldname="content")

    return False


def _resolve_user_sentinel_with_ticket(ticket: Document, expected: str) -> str | None:
    """Resolve all assignee condition sentinels to a concrete email address.

    - ``(requester)``    : the ticket's ``raised_by`` email
    - ``(current-user)`` : the current session user (any role)
    - ``(agent)``        : the session user, only if they are an active agent
    - ``(end-user)``     : the session user, only if they are NOT an active agent

    Returns None when the sentinel cannot be resolved (causes the condition to evaluate to False).
    """
    token = str(expected).strip().lower()

    if token == "(requester)":
        return ticket.raised_by or None

    if token == "(current-user)":
        user = frappe.session.user
        return user_email(user) if user and user != "Guest" else None

    return resolve_user_sentinel(expected, return_email=True)


def _eval_assignee_condition(
    ticket: Document, operator: str, expected: Any, before_doc: Document | frappe._dict | None = None
) -> bool:
    """Evaluate an assignee condition against a ticket's assignees (`_assign`).

    Supports == / != (is user assigned?) and all changed/not_changed variants
    (was a specific user added or removed from the assignment list?).
    """
    current = parse_assignees(ticket)

    if operator == "is":
        val = str(expected).strip().lower()
        if val == "set":
            return bool(current)
        if val == "not set":
            return not bool(current)
        return False

    if operator == "changed":
        if before_doc is None:
            return False
        return parse_assignees(before_doc) != current

    if operator == "not_changed":
        if before_doc is None:
            return False
        return parse_assignees(before_doc) == current

    resolved = _resolve_user_sentinel_with_ticket(ticket, str(expected)) if expected else None

    if operator == "==":
        return resolved in current if resolved else False

    if operator == "!=":
        return resolved not in current if resolved else True

    if before_doc is None:
        return False

    before = parse_assignees(before_doc)

    if operator == "changed_to":
        return bool(resolved and resolved in current and resolved not in before)

    if operator == "not_changed_to":
        return not bool(resolved and resolved in current and resolved not in before)

    if operator == "changed_from":
        return bool(resolved and resolved in before and resolved not in current)

    if operator == "not_changed_from":
        return not bool(resolved and resolved in before and resolved not in current)

    return False


def fire_created_triggers(ticket: Document) -> None:
    """Run the ``created`` pass, unless an app holds it back (`hdx_defer_created_pass`)."""
    if registry.defer_created_pass(ticket):
        frappe.db.set_value("HD Ticket", ticket.name, names.CREATED_PASS_PENDING, 1, update_modified=False)
        trigger_logger.info("Ticket %s | event=created | held back", ticket.name)
        return

    process_triggers(ticket, event="created")


def run_deferred_created_pass(ticket_name: str | int, *, fire: bool = True) -> bool:
    """Claim the owed ``created`` pass and, unless ``fire`` is False, run it.

    Returns False when nothing was owed or a concurrent worker already claimed it.
    """
    if not claim_created_pass(ticket_name):
        return False
    if not fire:
        trigger_logger.info("Ticket %s | event=created | claimed but not run", ticket_name)
        return True
    # Fresh, not cached: must see the state the held-back pass was waiting for.
    process_triggers(frappe.get_doc("HD Ticket", str(ticket_name)), event="created")
    return True


# Document events --------------------------------------------------------------


def ticket_after_insert(doc: Document, method: str | None = None) -> None:
    """HD Ticket after_insert: note the ticket, so writes during its own insert start no "updated" pass."""
    local("hdx_inserted_tickets", set).add(str(doc.name))


def ticket_on_update(doc: Document, method: str | None = None) -> None:
    """HD Ticket on_update: the "updated" pass, with the Communication whose arrival caused this save."""
    communication = _pop_communication(doc.name)
    if doc.flags.get("in_insert"):
        return
    process_triggers(doc, event="updated", before_doc=doc.get_doc_before_save(), communication=communication)


def communication_before_insert(doc: Document, method: str | None = None) -> None:
    """Communication before_insert: remember it for the ticket save Helpdesk makes on its arrival."""
    if doc.reference_doctype == "HD Ticket" and doc.reference_name:
        local("hdx_rule_communications", dict)[str(doc.reference_name)] = doc


def communication_after_insert(doc: Document, method: str | None = None) -> None:
    """Communication after_insert: the ticket's first Communication starts its "created" pass.

    Helpdesk inserts the ticket, then its first Communication. Later Communications reach rules through
    the ticket save Helpdesk makes on their arrival (ticket_on_update), so the status changes it makes
    (e.g. reopen on a customer reply) and the Communication are seen in the same pass.
    """
    if doc.reference_doctype != "HD Ticket" or not doc.reference_name:
        return

    # Bounded exists check: 0 / 1 / ≥ 2 Communications is all we need.
    Communication = frappe.qb.DocType("Communication")
    rows = (
        frappe.qb.from_(Communication)
        .select(Communication.name)
        .where(Communication.reference_doctype == "HD Ticket")
        .where(Communication.reference_name == str(doc.reference_name))
        .limit(2)
        .run()
    )
    if len(rows) == 1:
        fire_created_triggers(frappe.get_cached_doc("HD Ticket", doc.reference_name))


def communication_on_update(doc: Document, method: str | None = None) -> None:
    """Communication on_update: forget it once Helpdesk has handled it (it may not have saved the ticket)."""
    if doc.reference_doctype == "HD Ticket" and doc.reference_name:
        _pop_communication(doc.reference_name)


def _pop_communication(ticket_name: str | int) -> Document | None:
    return local("hdx_rule_communications", dict).pop(str(ticket_name), None)


def comment_after_insert(doc: Document, method: str | None = None) -> None:
    """HD Ticket Comment after_insert: an "updated" pass that knows the comment."""
    process_triggers(frappe.get_cached_doc("HD Ticket", doc.reference_ticket), event="updated", comment=doc)


def _skip_ticket(ticket_name: str | int) -> bool:
    return is_processing(ticket_name) or _was_inserted_in_this_request(ticket_name)


def tag_link_changed(doc: Document, method: str | None = None) -> None:
    """Tag Link after_insert / on_trash: an "updated" pass when a tag is added to or removed from a ticket.

    Stock's tag removal deletes Tag Link rows with frappe.db.delete, which runs no on_trash; only removals
    through Document.delete reach here.
    """
    if doc.document_type != "HD Ticket" or frappe.flags.get("hdx_syncing_tag_links"):
        return
    if _skip_ticket(doc.document_name):
        return
    process_triggers(frappe.get_doc("HD Ticket", doc.document_name), event="updated")


def todo_on_update(doc: Document, method: str | None = None) -> None:
    """ToDo on_update: an "updated" pass when someone is assigned to or unassigned from a ticket.

    Rule runs assign through the same ToDos; those changes are already part of the run, so skipped.
    """
    if doc.reference_type != "HD Ticket" or not doc.reference_name or not doc.allocated_to:
        return
    if frappe.flags.get("hdx_rules_flushing") or _skip_ticket(doc.reference_name):
        return

    before_todo = doc.get_doc_before_save()
    was_open = bool(before_todo) and before_todo.status == "Open"
    is_open = doc.status == "Open"
    if was_open == is_open:
        return

    ticket = frappe.get_doc("HD Ticket", doc.reference_name)
    assignees = _assign_list(ticket)
    before = set(assignees)
    if is_open:
        before.discard(doc.allocated_to)
    else:
        before.add(doc.allocated_to)
    before_doc = frappe._dict(ticket.as_dict())
    before_doc["_assign"] = json.dumps(sorted(before))
    process_triggers(ticket, event="updated", before_doc=before_doc)


def _assign_list(ticket: Document) -> list[str]:
    raw = ticket.get("_assign")
    try:
        return list(json.loads(raw)) if raw else []
    except TypeError, ValueError:
        return []
