"""Macros: preview and apply a macro's field changes and response on a ticket, one or in bulk."""

import gc
from typing import Any

import frappe
from frappe import N_, _
from frappe.desk.form.assign_to import _add as assign_add
from frappe.desk.form.assign_to import clear as assign_clear
from frappe.model.document import Document
from frappe.rate_limiter import rate_limit
from frappe.utils import strip_html_tags
from helpdesk.utils import is_agent

from frappe_helpdesk_essentials.common import names, registry
from frappe_helpdesk_essentials.rules.jinja import (
    restricted_render_template,
    safe_ticket_dict,
    safe_user_dict,
)
from frappe_helpdesk_essentials.rules.status import CLOSED

# Macro actions that are not HD Ticket fields. They use underscore-prefixed names in the action's field and
# are handled in apply_field_updates instead of ticket.update():
#   _assignee      replaces the ticket's assignees through Frappe's assign_to (ToDo and _assign)
#   _add_tags      adds tags, keeping the existing ones
#   _remove_tags   removes the given tags
#   _set_tags      replaces all tags with the given set
#   _add_follower  adds a Document Follow for a user
# A new one also needs a check in validate_special_value, a label in SPECIAL_FIELD_LABELS, and an option in
# SPECIAL_MACRO_ACTION_OPTIONS (MacroView.vue and NewMacroModal.vue).

SPECIAL_MACRO_FIELDS = {"_assignee", "_add_tags", "_remove_tags", "_set_tags", "_add_follower"}

# Marked for translation here and translated where shown (special_field_label).
SPECIAL_FIELD_LABELS = {
    "_assignee": N_("Assignee"),
    "_add_tags": N_("Add Tags"),
    "_remove_tags": N_("Remove Tags"),
    "_set_tags": N_("Set Tags"),
    "_add_follower": N_("Add Follower"),
}


def special_field_label(field: str) -> str:
    """The translated label of a special action, or the field itself."""
    label = SPECIAL_FIELD_LABELS.get(field)
    return _(label) if label else field


def _ensure_macro_enabled(macro: Document) -> None:
    if not int(macro.get("enabled") or 0):
        frappe.throw(_("This macro is disabled and cannot be applied."), frappe.ValidationError)


def _ensure_ticket_not_closed(ticket: Document) -> None:
    if (ticket.status or "") == CLOSED:
        frappe.throw(_("This ticket is closed and cannot be modified."), frappe.PermissionError)


# Stands for whoever applies the macro; resolved at apply time.
ME_SENTINEL = "@me"


def split_user_values(value: str | list[str] | tuple[str, ...] | None) -> list[str]:
    """Split a comma-separated, list or JSON-list user value into an ordered list without duplicates.

    `@me` is kept as it is: at save time the session user is the macro's author, not whoever applies it.
    `parse_user_values` resolves it.
    """
    if value is None:
        return []

    raw_values = value
    if isinstance(value, str):
        stripped = value.strip()
        if not stripped:
            return []
        if stripped.startswith("[") and stripped.endswith("]"):
            try:
                parsed = frappe.parse_json(stripped)
                if isinstance(parsed, list):
                    raw_values = parsed
                else:
                    raw_values = [stripped]
            except ValueError:
                raw_values = stripped.split(",")
        else:
            raw_values = stripped.split(",")

    if not isinstance(raw_values, list | tuple):
        raw_values = [raw_values]

    stripped_values = (str(user).strip() for user in raw_values)
    return list(dict.fromkeys(user for user in stripped_values if user))


def parse_user_values(value: str | list[str] | tuple[str, ...] | None) -> list[str]:
    """`split_user_values` with `@me` resolved to the session user, for use at apply time."""
    return list(
        dict.fromkeys(frappe.session.user if token == ME_SENTINEL else token for token in split_user_values(value))
    )


def validate_special_value(field: str, value: Any) -> None:
    """Check the value of a special action (tags, assignee, follower) names something that exists."""
    label = special_field_label(field)

    if field in ("_add_tags", "_remove_tags", "_set_tags"):
        if not value or not str(value).strip():
            frappe.throw(_("{0} requires at least one tag.").format(frappe.bold(label)))

    elif field == "_assignee":
        # `@me` is whoever applies the macro, so it is checked when the macro is applied, not here.
        tokens = split_user_values(value)
        if not tokens:
            frappe.throw(_("{0} requires at least one user.").format(frappe.bold(label)))
        missing = [user for user in tokens if user != ME_SENTINEL and not frappe.db.exists("User", user)]
        if missing:
            frappe.throw(_("{0}: user {1} does not exist.").format(frappe.bold(label), frappe.bold(", ".join(missing))))

    elif field == "_add_follower":
        if not value or not str(value).strip():
            frappe.throw(_("{0} requires a user.").format(frappe.bold(label)))
        if not frappe.db.exists("User", str(value).strip()):
            frappe.throw(_("{0}: user {1} does not exist.").format(frappe.bold(label), frappe.bold(value)))


def _validate_field_updates(field_updates: list[dict] | None) -> None:
    """Check an agent's `field_updates` payload.

    Each item needs `field` and `value`; a field must be a special action or an HD Ticket field that is
    neither in `SENSITIVE_MACRO_FIELDS` (system-managed) nor of an `EXCLUDED_FIELDTYPES` type.
    """
    if not field_updates:
        return

    if not isinstance(field_updates, list):
        frappe.throw(
            _("field_updates must be a list of objects with 'field' and 'value'."),
            frappe.ValidationError,
        )

    from frappe_helpdesk_essentials.helpdesk_essentials.doctype.hdx_macro.hdx_macro import (
        EXCLUDED_FIELDTYPES,
        SENSITIVE_MACRO_FIELDS,
    )

    ticket_meta = frappe.get_meta("HD Ticket")
    for idx, update in enumerate(field_updates):
        if not isinstance(update, dict) or "field" not in update or "value" not in update:
            frappe.throw(
                _("Each item in field_updates must have 'field' and 'value' keys (item {0}).").format(idx),
                frappe.ValidationError,
            )
        if not isinstance(update["field"], str) or not update["field"].strip():
            frappe.throw(
                _("Field name must be a non-empty string (item {0}).").format(idx),
                frappe.ValidationError,
            )
        field_name = update["field"].strip().lower()

        if field_name in SPECIAL_MACRO_FIELDS:
            validate_special_value(field_name, update["value"])
        else:
            if not ticket_meta.has_field(field_name):
                frappe.throw(
                    _("Field {0} does not exist on HD Ticket.").format(frappe.bold(update["field"])),
                    frappe.ValidationError,
                )
            docfield = ticket_meta.get_field(field_name)
            label = frappe.bold(_(docfield.label) if docfield and docfield.label else field_name)
            if field_name in SENSITIVE_MACRO_FIELDS:
                frappe.throw(_("{0} cannot be set by a macro.").format(label), frappe.ValidationError)
            if docfield and docfield.fieldtype in EXCLUDED_FIELDTYPES:
                frappe.throw(
                    _("{0} ({1}) cannot be set by a macro.").format(label, docfield.fieldtype),
                    frappe.ValidationError,
                )


def _duplicate_macro_attachments(macro_name: str) -> list[Document]:
    """Private, unattached copies of the macro's files, for the reply or comment to take over."""
    copies = []
    for file in _macro_files(macro_name, ["name"]):
        new_file = frappe.copy_doc(frappe.get_doc("File", file.name), ignore_no_copy=False)
        new_file.attached_to_doctype = None
        new_file.attached_to_name = None
        new_file.is_private = 1
        # The agent applying the macro may not read the macro's files; the private copy only joins their reply.
        new_file.insert(ignore_permissions=True)
        copies.append(new_file)
    return copies


def _macro_files(macro_name: str, fields: list[str]) -> list[frappe._dict]:
    return frappe.get_all(
        "File",
        filters={"attached_to_doctype": names.MACRO, "attached_to_name": macro_name},
        fields=fields,
    )


def _ticket_field_info(ticket_meta: Any, field_name: str) -> dict:
    """An HD Ticket field's name, label, type and options, for the input widget."""
    meta_field = ticket_meta.get_field(field_name)
    return {
        "field": field_name,
        "label": (meta_field.label if meta_field else None) or field_name,
        "fieldtype": (meta_field.fieldtype if meta_field else None) or "Data",
        "options": meta_field.options if meta_field else None,
    }


def apply_field_updates(ticket: Document, field_updates: dict) -> list[str]:
    """Apply field updates, regular and special, to an HD Ticket and return the field names.

    Tags and followers are written to the database first. Regular fields then go through `ticket.save()` so
    form hooks and validations run. The assignee goes last, through Frappe's assign_to.
    """
    from frappe_helpdesk_essentials.rules.tags import add_tags, remove_tags, set_tags

    if not field_updates:
        return []

    merged_updates = {field.strip().lower(): value for field, value in field_updates.items()}

    regular_updates = {}
    special_actions = []
    assignees = None
    for field, value in merged_updates.items():
        if field == "_assignee":
            assignees = parse_user_values(value)
        elif field in SPECIAL_MACRO_FIELDS:
            special_actions.append((field, value))
        else:
            regular_updates[field] = value

    # The ticket save below fires triggers once for everything; tag writes before it should not.
    skip_trigger_on_tags = bool(regular_updates)

    for field, value in special_actions:
        if field == "_add_tags":
            add_tags("HD Ticket", ticket, value, _skip_triggers=skip_trigger_on_tags)
        elif field == "_remove_tags":
            remove_tags("HD Ticket", ticket, value, _skip_triggers=skip_trigger_on_tags)
        elif field == "_set_tags":
            set_tags("HD Ticket", ticket, value, _skip_triggers=skip_trigger_on_tags)
        elif field == "_add_follower":
            # Inserted directly: follow_document() does nothing for users without document_follow_notify.
            if not frappe.db.exists(
                "Document Follow",
                {"ref_doctype": "HD Ticket", "ref_docname": ticket.name, "user": value},
            ):
                # Macro callers passed the ticket write check; adding another user's follow needs this bypass.
                frappe.get_doc(
                    {
                        "doctype": "Document Follow",
                        "ref_doctype": "HD Ticket",
                        "ref_docname": ticket.name,
                        "user": value,
                    }
                ).insert(ignore_permissions=True)

    if special_actions:
        # The tag helpers write straight to the database; triggers fired by the save below read the
        # ticket in memory, so bring its tags up to date or their tag actions would drop these.
        ticket._user_tags = frappe.db.get_value("HD Ticket", ticket.name, "_user_tags")

    if regular_updates:
        ticket.update(regular_updates)
        # The caller already passed ticket.check_permission("write").
        ticket.flags.ignore_permissions = True
        ticket.save()

    if assignees is not None:
        # Same as the save above; assign_to's own check would refuse assigning on behalf of a manager-set macro.
        assign_clear("HD Ticket", ticket.name, ignore_permissions=True)
        if assignees:
            assign_add(
                {"doctype": "HD Ticket", "name": ticket.name, "assign_to": assignees},
                ignore_permissions=True,
            )

    from frappe_helpdesk_essentials.rules.triggers import note_ticket_update

    # Inside single_trigger_run, a write that starts no pass of its own (a tag removal) still gets the run.
    note_ticket_update(ticket.name)
    return list(merged_updates.keys())


def _apply_macro_to_ticket(
    macro: Document,
    ticket: Document,
    field_updates: list[dict] | None = None,
    response: str | None = None,
    source: str = "macro",
) -> None:
    from frappe_helpdesk_essentials.rules.triggers import single_trigger_run

    _ensure_ticket_not_closed(ticket)
    registry.macro_before_apply(ticket, macro=macro, field_updates=field_updates, source=source)
    # One trigger run after the field changes, assignee, tags and response, instead of one at the first write.
    with single_trigger_run(ticket.name):
        _apply_macro_to_ticket_inner(macro, ticket, field_updates, response)


def merged_macro_updates(macro: Document | None, field_updates: list[dict] | None) -> dict:
    """The macro's actions, with the agent's overrides on top."""
    merged = {action.field.strip().lower(): action.value for action in macro.actions} if macro else {}
    for update in field_updates or []:
        merged[update["field"].strip().lower()] = update["value"]
    return merged


def _apply_macro_to_ticket_inner(
    macro: Document,
    ticket: Document,
    field_updates: list[dict] | None,
    response: str | None,
) -> None:
    apply_field_updates(ticket, merged_macro_updates(macro, field_updates))

    if response is not None:
        final_response = response
    elif macro.has_response and macro.response:
        final_response = restricted_render_template(macro.response, _response_context(ticket, ticket))
    else:
        final_response = None

    if final_response and strip_html_tags(final_response).strip():
        attachment_copies = _duplicate_macro_attachments(macro.name)
        if (macro.response_type or "Communication") == "Comment":
            # new_comment takes file URLs, reply_via_agent takes File names.
            ticket.new_comment(
                final_response,
                attachments=[{"file_url": file_copy.file_url} for file_copy in attachment_copies],
            )
        else:
            ticket.reply_via_agent(
                final_response,
                attachments=[file_copy.name for file_copy in attachment_copies],
            )


def _response_context(ticket: Document, ticket_data: Document | dict) -> dict:
    """The template context for a macro's response; `ticket_data` is the ticket as the response sees it."""
    current_user = frappe.session.user
    requester_user = (
        frappe.db.get_value("User", {"email": ticket.raised_by}, "name") if ticket.get("raised_by") else None
    )
    return {
        "ticket": safe_ticket_dict(ticket_data),
        "current_user": safe_user_dict(current_user) if current_user and current_user != "Guest" else {},
        "customer": frappe.get_cached_doc("HD Customer", ticket.customer).as_dict() if ticket.get("customer") else {},
        "requester": safe_user_dict(requester_user),
    }


@frappe.whitelist(methods=["GET", "POST"])
@frappe.read_only()
def preview_macro(macro_name: str, ticket_id: str | int) -> dict:
    """The changes a macro would make to a ticket, for the agent to review and edit before applying.

    Each field update carries its current and new value and the field metadata the input widget needs; the
    response is rendered as apply_macro would render it.
    """
    if not is_agent():
        frappe.throw(_("Only agents can preview macros."), frappe.PermissionError)

    macro = frappe.get_doc(names.MACRO, macro_name)
    macro.check_permission("read")

    ticket = frappe.get_doc("HD Ticket", str(ticket_id))
    ticket.check_permission("read")

    ticket_meta = frappe.get_meta("HD Ticket")

    field_updates = []
    for action in macro.actions:
        field_name = action.field.strip().lower()
        if field_name in SPECIAL_MACRO_FIELDS:
            if field_name in ("_add_tags", "_remove_tags", "_set_tags"):
                current_value = frappe.db.get_value("HD Ticket", ticket_id, "_user_tags") or ""
            elif field_name == "_assignee":
                current_value = frappe.db.get_value("HD Ticket", ticket_id, "_assign") or "[]"
            else:
                current_value = None

            field_updates.append(
                {
                    "field": field_name,
                    "label": special_field_label(field_name),
                    "fieldtype": field_name,
                    "options": None,
                    "current_value": current_value,
                    "new_value": action.value,
                }
            )
        else:
            field_updates.append(
                {
                    **_ticket_field_info(ticket_meta, field_name),
                    "current_value": ticket.get(field_name),
                    "new_value": action.value,
                }
            )

    # The response renders against the ticket as it would be after the field updates, as in apply_macro.
    simulated_ticket = ticket.as_dict()
    for action in macro.actions:
        field_name = action.field.strip().lower()
        if field_name not in SPECIAL_MACRO_FIELDS:
            simulated_ticket[field_name] = action.value

    response = None
    if macro.has_response and macro.response:
        response = restricted_render_template(macro.response, _response_context(ticket, simulated_ticket))

    return {
        "field_updates": field_updates,
        "response": response,
        "response_type": macro.response_type or "Communication",
        "attachments": _macro_files(macro.name, ["name", "file_name", "file_url"]),
    }


@frappe.whitelist(methods=["POST"])
def apply_macro(
    macro_name: str,
    ticket_id: str,
    field_updates: str | list[dict] | None = None,
    response: str | None = None,
) -> None:
    """Apply a macro to a ticket, with the agent's overrides.

    `field_updates` (`[{"field", "value"}]`) override the macro's actions for those fields; `response`
    replaces its rendered response, and an empty string sends none.
    """
    if not is_agent():
        frappe.throw(_("Only agents can apply macros."), frappe.PermissionError)

    if isinstance(field_updates, str):
        field_updates = frappe.parse_json(field_updates)

    _validate_field_updates(field_updates)

    macro = frappe.get_doc(names.MACRO, macro_name)
    macro.check_permission("read")
    _ensure_macro_enabled(macro)

    ticket = frappe.get_doc("HD Ticket", str(ticket_id))
    ticket.check_permission("write")

    _apply_macro_to_ticket(
        macro=macro,
        ticket=ticket,
        field_updates=field_updates,
        response=response,
    )


@frappe.whitelist(methods=["POST"])
def submit_ticket_changes(
    ticket_id: str | int,
    macro_name: str | None = None,
    field_updates: str | list[dict] | None = None,
    reply: str | dict | None = None,
    comment: str | dict | None = None,
    skip_fields: str | list[str] | None = None,
) -> dict:
    """Apply a staged macro's changes and send the reply, or add the comment, in one request.

    The changes are the macro's actions (`macro_name`), with `field_updates` on top and without
    `skip_fields`, the fields the agent changed by hand after staging the macro; the message is what
    the agent sends from the editor (`reply`: `{"message", "to", "cc", "bcc", "attachments",
    "from_email"}` as reply_via_agent takes them; `comment`: `{"content", "attachments"}`), not the
    macro's response. One trigger run sees the changes and the message together, and a failure anywhere (e.g.
    no outgoing email account) rolls back all of it.
    """
    from frappe_helpdesk_essentials.rules.triggers import single_trigger_run

    if not is_agent():
        frappe.throw(_("Only agents can apply macros."), frappe.PermissionError)
    if isinstance(field_updates, str):
        field_updates = frappe.parse_json(field_updates)
    _validate_field_updates(field_updates)
    skipped = {str(field).strip().lower() for field in (frappe.parse_json(skip_fields) or [])} if skip_fields else set()
    reply, comment = _as_dict(reply, _("Reply")), _as_dict(comment, _("Comment"))
    if reply and comment:
        frappe.throw(_("Send a reply or a comment, not both."))

    macro = None
    if macro_name:
        macro = frappe.get_doc(names.MACRO, macro_name)
        macro.check_permission("read")
        _ensure_macro_enabled(macro)

    ticket = frappe.get_doc("HD Ticket", str(ticket_id))
    ticket.check_permission("write")
    _ensure_ticket_not_closed(ticket)
    registry.macro_before_apply(ticket, macro=macro, field_updates=field_updates, source="submit")

    updated: list[str] = []
    with single_trigger_run(ticket.name):
        updates = {
            field: value for field, value in merged_macro_updates(macro, field_updates).items() if field not in skipped
        }
        if updates:
            updated = apply_field_updates(ticket, updates)
            # The message goes out from the saved ticket.
            ticket = frappe.get_doc("HD Ticket", ticket.name)
        if reply:
            ticket.reply_via_agent(
                reply.get("message") or "",
                from_email=reply.get("from_email") or None,
                to=reply.get("to") or None,
                cc=reply.get("cc") or None,
                bcc=reply.get("bcc") or None,
                attachments=reply.get("attachments") or [],
            )
        elif comment:
            ticket.new_comment(comment.get("content") or "", attachments=comment.get("attachments") or [])
    return {"updated_fields": updated}


def _as_dict(value: str | dict | None, label: str) -> dict | None:
    if value in (None, ""):
        return None
    if isinstance(value, str):
        value = frappe.parse_json(value)
    if not isinstance(value, dict):
        frappe.throw(_("{0} must be an object.").format(label))
    return value


# Tickets per background job.
BULK_MACRO_CHUNK_SIZE = 100
# Caps the work one request can queue.
BULK_MACRO_MAX_TICKETS = 1000
# Bulk runs per agent per minute; each can queue BULK_MACRO_MAX_TICKETS tickets.
BULK_MACRO_RUNS_PER_MINUTE = 10
# Within a chunk, commit every this many tickets, so a job that dies midway keeps (and skips on a retry) the
# tickets it already did.
BULK_MACRO_COMMIT_EVERY = 50


@frappe.whitelist(methods=["POST"])
@rate_limit(limit=BULK_MACRO_RUNS_PER_MINUTE, seconds=60)
def apply_macro_bulk(macro_name: str, ticket_ids: str | list[str | int], bulk_id: str | None = None) -> dict:
    """Queue the macro for the tickets as background jobs of BULK_MACRO_CHUNK_SIZE tickets each."""
    if not is_agent():
        frappe.throw(_("Only agents can apply macros."), frappe.PermissionError)

    if isinstance(ticket_ids, str):
        ticket_ids = frappe.parse_json(ticket_ids)

    if not isinstance(ticket_ids, list):
        frappe.throw(
            _("ticket_ids must be a list of ticket IDs."),
            frappe.ValidationError,
        )
    if len(ticket_ids) > BULK_MACRO_MAX_TICKETS:
        frappe.throw(
            _("A macro can be applied to at most {0} tickets at a time.").format(BULK_MACRO_MAX_TICKETS),
            frappe.ValidationError,
        )

    normalized_ticket_ids = []
    seen = set()
    for idx, ticket_id in enumerate(ticket_ids):
        if not isinstance(ticket_id, str | int):
            frappe.throw(
                _("Each ticket_id must be a non-empty string or number (item {0}).").format(idx),
                frappe.ValidationError,
            )
        normalized = str(ticket_id).strip()
        if not normalized:
            frappe.throw(
                _("Each ticket_id must be a non-empty string or number (item {0}).").format(idx),
                frappe.ValidationError,
            )
        if normalized in seen:
            continue
        seen.add(normalized)
        normalized_ticket_ids.append(normalized)

    if not normalized_ticket_ids:
        frappe.throw(
            _("ticket_ids must contain at least one ticket ID."),
            frappe.ValidationError,
        )

    macro = frappe.get_doc(names.MACRO, macro_name)
    macro.check_permission("read")
    _ensure_macro_enabled(macro)

    chunks = [list(chunk) for chunk in frappe.utils.create_batch(normalized_ticket_ids, BULK_MACRO_CHUNK_SIZE)]
    bulk_id = bulk_id or frappe.generate_hash(length=12)

    for chunk in chunks:
        frappe.enqueue(
            "frappe_helpdesk_essentials.rules.macros._process_macro_chunk",
            queue="long",
            macro_name=macro_name,
            ticket_ids=chunk,
            user=frappe.session.user,
            bulk_id=bulk_id,
        )

    return {
        "enqueued": True,
        "macro_name": macro_name,
        "bulk_id": bulk_id,
        "total_count": len(normalized_ticket_ids),
        "chunk_count": len(chunks),
    }


def _process_macro_chunk(macro_name: str, ticket_ids: list[str], user: str, bulk_id: str) -> None:
    """Background job: apply the macro to each ticket, then tell the user how many failed."""
    # The job acts as the agent who queued it, so their permissions apply to every ticket.
    frappe.set_user(user)  # nosemgrep: frappe-semgrep.rules.security.frappe-setuser

    failed_ticket_ids = []
    applied: list[str] = []
    try:
        macro = frappe.get_doc(names.MACRO, macro_name)

        for idx, ticket_id in enumerate(ticket_ids):
            if frappe.cache.exists(_bulk_done_key(bulk_id, ticket_id)):
                # This chunk already ran (a retried or restarted job): the ticket has the macro.
                continue
            savepoint = f"hdx_macro_bulk_{frappe.generate_hash(length=8)}"
            frappe.db.savepoint(savepoint)
            try:
                ticket = frappe.get_doc("HD Ticket", ticket_id)
                ticket.check_permission("write")
                _apply_macro_to_ticket(macro=macro, ticket=ticket, source="macro_bulk")
                frappe.db.release_savepoint(savepoint)
                applied.append(ticket_id)
            except Exception:
                frappe.db.rollback(save_point=savepoint)
                failed_ticket_ids.append(ticket_id)
                frappe.log_error(
                    title="Bulk macro failed",
                    message=f"Ticket {ticket_id}, macro {macro_name}\n\n{frappe.get_traceback()}",
                    reference_doctype="HD Ticket",
                    reference_name=ticket_id,
                )

            if idx and idx % BULK_MACRO_COMMIT_EVERY == 0:
                # Background job: keep the tickets done so far.
                frappe.db.commit()  # nosemgrep
                _mark_bulk_done(bulk_id, applied)

        # Background job: commit before marking the tickets done.
        frappe.db.commit()  # nosemgrep
        _mark_bulk_done(bulk_id, applied)
    except Exception:
        # A failure outside the per-ticket loop, such as loading the macro, fails the whole chunk.
        frappe.log_error(
            title="Bulk macro chunk failed",
            message=f"Macro {macro_name}\n\n{frappe.get_traceback()}",
            reference_doctype=names.MACRO,
            reference_name=macro_name,
        )
        failed_ticket_ids = list(ticket_ids)

    failed_count = len(failed_ticket_ids)
    payload = {
        "bulk_id": bulk_id,
        "success_count": len(ticket_ids) - failed_count,
        "failed_count": failed_count,
    }
    if failed_ticket_ids:
        payload["failed_ticket_ids"] = failed_ticket_ids
    frappe.publish_realtime(
        "hdx:bulk_macro_chunk_complete",
        payload,
        user=user,
        after_commit=True,
    )

    # Free the chunk's documents before the long-queue worker takes its next job.
    gc.collect()


BULK_DONE_SECONDS = 24 * 60 * 60


def _bulk_done_key(bulk_id: str, ticket_id: str) -> str:
    return f"hdx_bulk_macro_done:{bulk_id}:{ticket_id}"


def _mark_bulk_done(bulk_id: str, applied: list[str]) -> None:
    """Remember the tickets whose change is committed, so a chunk that runs again skips them."""
    for ticket_id in applied:
        frappe.cache.set_value(_bulk_done_key(bulk_id, ticket_id), 1, expires_in_sec=BULK_DONE_SECONDS)
    applied.clear()


@frappe.whitelist(methods=["GET", "POST"])
@frappe.read_only()
def get_macro_actions(macro_name: str) -> dict:
    """A macro's actions for the new-ticket form, where there is no ticket yet.

    Only the assignee and actions on HD Ticket fields are returned; the other special actions are left out.
    """
    if not is_agent():
        frappe.throw(_("Only agents can use macros."), frappe.PermissionError)

    macro = frappe.get_doc(names.MACRO, macro_name)
    macro.check_permission("read")
    _ensure_macro_enabled(macro)

    ticket_meta = frappe.get_meta("HD Ticket")

    actions = []
    for action in macro.actions:
        field_name = action.field.strip().lower()
        if field_name == "_assignee":
            actions.append(
                {
                    "field": "_assignee",
                    "label": special_field_label("_assignee"),
                    "fieldtype": "Link",
                    "options": "HD Agent",
                    "value": action.value,
                }
            )
            continue
        if field_name in SPECIAL_MACRO_FIELDS:
            continue

        actions.append({**_ticket_field_info(ticket_meta, field_name), "value": action.value})

    response = macro.response if macro.has_response and macro.response else None

    return {
        "actions": actions,
        "response": response,
        "response_type": macro.response_type or "Communication",
        "attachments": _macro_files(macro.name, ["name", "file_name", "file_url"]),
    }
