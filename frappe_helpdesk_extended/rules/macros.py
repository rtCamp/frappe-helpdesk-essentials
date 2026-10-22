"""Macros: preview and apply a macro's field changes and response on a ticket, one or in bulk."""

import frappe
from frappe import _
from frappe.desk.form.assign_to import _add as assign_add
from frappe.desk.form.assign_to import clear as assign_clear
from frappe.model.document import Document
from frappe.utils import strip_html_tags
from helpdesk.utils import is_agent

from frappe_helpdesk_extended.common import names, registry
from frappe_helpdesk_extended.rules.jinja import (
    restricted_render_template,
    safe_ticket_dict,
    safe_user_dict,
)

# =============================================================================
# SPECIAL MACRO ACTIONS
# =============================================================================
# Macro actions include several built-in actions that do not correspond
# to plain fields on the ticket form — things like assigning an agent, managing
# tags, or adding a follower. HD Ticket has no native equivalents for these.
#
# To support them without changing the macro action schema (field + value),
# we use underscore-prefixed sentinel values for field. When a macro is
# applied, these sentinels are intercepted before the generic ticket.update()
# call and routed to their own handlers.
#
# Current special actions:
#   _assignee     — Replaces the ticket's current assignees with one or more users, through
#                   Helpdesk's assignment (ToDo + _assign).
#   _add_tags     — Appends tags to the ticket without removing existing ones.
#   _remove_tags  — Removes specific tags from the ticket, leaving others intact.
#   _set_tags     — Replaces ALL existing tags with the given set (destructive).
#   _add_follower — Adds a user as a follower via Frappe's Document Follow system.
#
# To add a new special action:
#   1. Add the sentinel name to SPECIAL_MACRO_FIELDS and SPECIAL_FIELD_LABELS below.
#   2. Add a handler branch in apply_field_updates().
#   3. Add validation in HDXMacro._validate_special_action() (hdx_macro.py).
#   4. Add the option + value input in SPECIAL_MACRO_ACTION_OPTIONS (MacroView.vue).
# =============================================================================

SPECIAL_MACRO_FIELDS = {"_assignee", "_add_tags", "_remove_tags", "_set_tags", "_add_follower"}

SPECIAL_FIELD_LABELS = {
    "_assignee": "Assignee",
    "_add_tags": "Add Tags",
    "_remove_tags": "Remove Tags",
    "_set_tags": "Set Tags",
    "_add_follower": "Add Follower",
}

# Fields outside HD Ticket (e.g. another app's per-ticket record) come from the `hdx_macro_fields`
# registry: each entry owns a prefix, and an update to "<prefix><field>" is validated and applied by it.

LOCKED_STATUS = "Closed"


def _ensure_macro_enabled(macro: Document) -> None:
    if not int(macro.get("enabled") or 0):
        frappe.throw(_("This macro is disabled and cannot be applied."), frappe.ValidationError)


def _ensure_ticket_not_closed(ticket: Document) -> None:
    if (ticket.status or "") == LOCKED_STATUS:
        frappe.throw(_("This ticket is closed and cannot be modified."), frappe.PermissionError)


#: Sentinel standing for "whoever is applying this", resolved at apply time.
ME_SENTINEL = "@me"


def split_user_values(value: str | list[str] | tuple[str, ...] | None) -> list[str]:
    """Tokenize csv / list / json-list user values into an ordered unique list.

    Raw tokens only: the ``@me`` sentinel is returned verbatim. Callers that
    need concrete users go through ``parse_user_values``. At save time the
    session user is the macro AUTHOR, not the applier, so validation keeps the
    sentinel unresolved.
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
            except Exception:
                raw_values = stripped.split(",")
        else:
            raw_values = stripped.split(",")

    if not isinstance(raw_values, list | tuple):
        raw_values = [raw_values]

    users = []
    seen = set()
    for user in raw_values:
        normalized = str(user).strip()
        if not normalized:
            continue
        if normalized in seen:
            continue
        seen.add(normalized)
        users.append(normalized)
    return users


def parse_user_values(value: str | list[str] | tuple[str, ...] | None) -> list[str]:
    """Normalize user values from csv/list into an ordered unique list.

    Resolves the ``@me`` sentinel against ``frappe.session.user`` -- correct at
    apply time, wrong at authoring time (see ``split_user_values``).
    """
    users = []
    seen = set()
    for token in split_user_values(value):
        normalized = frappe.session.user if token == ME_SENTINEL else token
        if normalized in seen:
            continue
        seen.add(normalized)
        users.append(normalized)
    return users


def _registered_field(field_name: str) -> tuple[dict | None, str | None]:
    """(registry entry, fieldname without prefix) for a field another app provides, or (None, None)."""
    for entry in registry.macro_fields():
        if field_name.startswith(entry["prefix"]):
            return entry, field_name[len(entry["prefix"]) :]
    return None, None


def _validate_field_updates(field_updates: list[dict] | None) -> list[dict]:
    """Validate, normalize, and dedupe a ``field_updates`` payload.

    Enforces
    ``SENSITIVE_MACRO_FIELDS`` (system-managed fields that no agent
    action should ever set directly) and ``EXCLUDED_FIELDTYPES``
    (non-value fieldtypes).

    Normalization: field names are lowercased + stripped. When the same
    field appears multiple times, the later entry wins so the draft
    client can send the latest value without deduping on the client.

    Returns the normalized list; an empty input yields ``[]``.
    """
    if not field_updates:
        return []

    if not isinstance(field_updates, list):
        frappe.throw(
            _("field_updates must be a list of objects with 'field' and 'value'."),
            frappe.ValidationError,
        )

    from frappe_helpdesk_extended.helpdesk_extended.doctype.hdx_macro.hdx_macro import (
        EXCLUDED_FIELDTYPES,
        SENSITIVE_MACRO_FIELDS,
    )

    ticket_meta = frappe.get_meta("HD Ticket")
    normalized: list[dict] = []
    seen_fields: set[str] = set()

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

        entry, registered_field = _registered_field(field_name)
        if entry:
            if not registered_field or registered_field in (entry.get("read_only") or ()):
                frappe.throw(
                    _("{0} cannot be modified here (item {1}).").format(frappe.bold(field_name), idx),
                    frappe.ValidationError,
                )
            if entry.get("validate"):
                frappe.get_attr(entry["validate"])(registered_field, update["value"])
        elif field_name not in SPECIAL_MACRO_FIELDS:
            if not ticket_meta.has_field(field_name):
                frappe.throw(
                    _("Field {0} does not exist on HD Ticket.").format(frappe.bold(update["field"])),
                    frappe.ValidationError,
                )
            if field_name in SENSITIVE_MACRO_FIELDS:
                frappe.throw(
                    _("{0} is a system-managed field and cannot be modified here.").format(frappe.bold(field_name)),
                    frappe.ValidationError,
                )
            df = ticket_meta.get_field(field_name)
            if df and df.fieldtype in EXCLUDED_FIELDTYPES:
                frappe.throw(
                    _("{0} ({1}) cannot be edited.").format(frappe.bold(df.label or field_name), df.fieldtype),
                    frappe.ValidationError,
                )

        if field_name in seen_fields:
            normalized = [n for n in normalized if n["field"] != field_name]
        seen_fields.add(field_name)
        normalized.append({"field": field_name, "value": update["value"]})

    return normalized


def _duplicate_macro_attachments(macro_name: str) -> list[Document]:
    """Duplicate File docs attached to the macro so they can be moved to Communication/Comment."""
    files = frappe.get_all(
        "File",
        filters={"attached_to_doctype": names.MACRO, "attached_to_name": macro_name},
        fields=["name"],
    )
    copies = []
    for f in files:
        new_file = frappe.copy_doc(frappe.get_doc("File", f.name), ignore_no_copy=False)
        new_file.attached_to_doctype = None
        new_file.attached_to_name = None
        new_file.is_private = 1
        # The agent applying the macro may not read the macro's files; the private copy only joins their reply.
        new_file.insert(ignore_permissions=True)
        copies.append(new_file)
    return copies


def apply_field_updates(ticket: Document, field_updates: list[dict] | dict | None) -> list[str]:
    """Apply a set of field updates (regular + special + registered) to an HD Ticket.

    1. Tags and followers write to the database directly.
    2. Regular HD Ticket fields go through ``ticket.update()`` + ``ticket.save()`` so form hooks and
       validations still fire.
    3. The assignee (Helpdesk's assign_to) and registered fields go last, after the save.

    Accepts either a list of ``{"field", "value"}`` dicts (the wire format) or a pre-merged dict.
    Returns the list of field names that were written to.
    """
    from frappe_helpdesk_extended.rules.tags import add_tags, remove_tags, set_tags

    if not field_updates:
        return []

    if isinstance(field_updates, list):
        merged_updates = {}
        for update in field_updates:
            merged_updates[update["field"].strip().lower()] = update["value"]
    else:
        merged_updates = {k.strip().lower(): v for k, v in field_updates.items()}

    regular_updates = {}
    registered_updates: dict[str, tuple[dict, dict]] = {}
    special_actions = []
    assignees = None
    for field, value in merged_updates.items():
        entry, registered_field = _registered_field(field)
        if entry:
            registered_updates.setdefault(entry["prefix"], (entry, {}))[1][registered_field] = value
        elif field == "_assignee":
            # "@me" is whoever applies the macro.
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
            # Use direct insert rather than follow_document() because that helper
            # silently no-ops when the user hasn't enabled document_follow_notify
            # in their profile — a macro action should always add the follower.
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
        # Macros: the caller passed ticket.check_permission("write"). Rules: they run as system automation.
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

    for entry, updates in registered_updates.values():
        frappe.get_attr(entry["apply"])(ticket, updates)

    from frappe_helpdesk_extended.rules.triggers import note_ticket_update

    # Inside single_trigger_run: a write that starts no pass of its own (a tag removal) still gets the run
    note_ticket_update(ticket.name)
    return list(merged_updates.keys())


def _apply_macro_to_ticket(
    macro: Document,
    ticket: Document,
    field_updates: list[dict] | None = None,
    response: str | None = None,
    source: str = "macro",
) -> None:
    from frappe_helpdesk_extended.rules.triggers import single_trigger_run

    _ensure_ticket_not_closed(ticket)
    registry.macro_before_apply(ticket, macro=macro, field_updates=field_updates, source=source)
    # One trigger run after the field changes, assignee, tags and the response, instead of one at the first write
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
        current_user = frappe.session.user
        requester_user = (
            frappe.db.get_value("User", {"email": ticket.raised_by}, "name") if ticket.get("raised_by") else None
        )
        template_ctx = {
            # See safe_ticket_dict — strips SLA/feedback/merge/computed
            # fields so they cannot be rendered into outgoing content.
            "ticket": safe_ticket_dict(ticket),
            "current_user": safe_user_dict(current_user) if current_user and current_user != "Guest" else {},
            "customer": frappe.get_cached_doc("HD Customer", ticket.customer).as_dict()
            if ticket.get("customer")
            else {},
            "requester": safe_user_dict(requester_user),
        }
        final_response = restricted_render_template(
            macro.response,
            template_ctx,
        )
    else:
        final_response = None

    if final_response and strip_html_tags(final_response).strip():
        attachment_copies = _duplicate_macro_attachments(macro.name)
        if (macro.response_type or "Communication") == "Comment":
            # new_comment expects list of dicts with file_url
            ticket.new_comment(
                final_response,
                attachments=[{"file_url": f.file_url} for f in attachment_copies],
            )
        else:
            # reply_via_agent expects list of File doc names
            ticket.reply_via_agent(
                final_response,
                attachments=[f.name for f in attachment_copies],
            )


@frappe.whitelist(methods=["GET", "POST"])
@frappe.read_only()
def preview_macro(macro_name: str, ticket_id: str | int) -> dict:
    """Return a preview of the changes a macro will apply to a ticket.

    Returns field updates with current and new values (plus field metadata for
    rendering the right input widget), and the rendered response string so the
    agent can review and modify before applying.

    Args:
        macro_name: Name of the HDX Macro document.
        ticket_id: Name of the HD Ticket document.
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
        entry, registered_field = _registered_field(field_name)

        if entry:
            current = entry.get("current_value")
            field_updates.append(
                {
                    "field": field_name,
                    "label": registered_field,
                    "fieldtype": "Data",
                    "options": None,
                    "current_value": frappe.get_attr(current)(ticket, registered_field) if current else None,
                    "new_value": action.value,
                }
            )
        elif field_name in SPECIAL_MACRO_FIELDS:
            if field_name in ("_add_tags", "_remove_tags", "_set_tags"):
                current_value = frappe.db.get_value("HD Ticket", ticket_id, "_user_tags") or ""
            elif field_name == "_assignee":
                current_value = frappe.db.get_value("HD Ticket", ticket_id, "_assign") or "[]"
            else:
                current_value = None

            field_updates.append(
                {
                    "field": field_name,
                    "label": SPECIAL_FIELD_LABELS[field_name],
                    "fieldtype": field_name,
                    "options": None,
                    "current_value": current_value,
                    "new_value": action.value,
                }
            )
        else:
            meta_field = ticket_meta.get_field(field_name)
            field_updates.append(
                {
                    "field": field_name,
                    "label": (meta_field.label if meta_field else None) or field_name,
                    "fieldtype": (meta_field.fieldtype if meta_field else None) or "Data",
                    "options": meta_field.options if meta_field else None,
                    "current_value": ticket.get(field_name),
                    "new_value": action.value,
                }
            )

    # Simulate the ticket state after field updates so the preview response
    # matches what apply_macro will actually render and send.
    simulated_ticket = ticket.as_dict()
    for action in macro.actions:
        field_name = action.field.strip().lower()
        if field_name not in SPECIAL_MACRO_FIELDS and not _registered_field(field_name)[0]:
            simulated_ticket[field_name] = action.value

    response = None
    if macro.has_response and macro.response:
        current_user = frappe.session.user
        requester_user = (
            frappe.db.get_value("User", {"email": ticket.raised_by}, "name") if ticket.get("raised_by") else None
        )
        preview_ctx = {
            # Must match apply_macro's production context — strip
            # sensitive fields here too so the preview's rendered output
            # reflects what the agent will actually send.
            "ticket": safe_ticket_dict(simulated_ticket),
            "current_user": safe_user_dict(current_user) if current_user and current_user != "Guest" else {},
            "customer": frappe.get_cached_doc("HD Customer", ticket.customer).as_dict()
            if ticket.get("customer")
            else {},
            "requester": safe_user_dict(requester_user),
        }
        response = restricted_render_template(
            macro.response,
            preview_ctx,
        )

    macro_attachments = frappe.get_all(
        "File",
        filters={"attached_to_doctype": names.MACRO, "attached_to_name": macro.name},
        fields=["name", "file_name", "file_url"],
    )

    return {
        "field_updates": field_updates,
        "response": response,
        "response_type": macro.response_type or "Communication",
        "attachments": macro_attachments,
    }


@frappe.whitelist(methods=["POST"])
def apply_macro(
    macro_name: str,
    ticket_id: str,
    field_updates: str | list[dict] | None = None,
    response: str | None = None,
) -> None:
    """Apply a macro to a ticket, with optional agent overrides.

    The macro's actions and response are used as the base. Any field_updates
    provided by the agent override the macro's values for those fields. If
    response is provided, it overrides the macro's rendered response.

    Args:
        macro_name: Name of the HDX Macro document.
        ticket_id: Name of the HD Ticket document.
        field_updates: Optional list of {"field": "...", "value": "..."} dicts
            that override the macro's field actions.
        response: Optional response string that overrides the macro's rendered
            response. Pass an empty string to suppress sending a response.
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
    _ensure_ticket_not_closed(ticket)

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
) -> dict:
    """Apply a staged macro's changes and send the reply, or add the comment, in one request.

    The changes are the macro's actions (``macro_name``), with ``field_updates`` on top; the message is what
    the agent sends from the editor (``reply``: ``{"message", "to", "cc", "bcc", "attachments",
    "from_email"}`` as reply_via_agent takes them; ``comment``: ``{"content", "attachments"}``), not the
    macro's response. One trigger run sees the changes and the message together, and a failure anywhere (e.g.
    no outgoing email account) rolls back all of it.
    """
    from frappe_helpdesk_extended.rules.triggers import single_trigger_run

    if not is_agent():
        frappe.throw(_("Only agents can apply macros."), frappe.PermissionError)
    if isinstance(field_updates, str):
        field_updates = frappe.parse_json(field_updates)
    _validate_field_updates(field_updates)
    reply, comment = _as_dict(reply, "reply"), _as_dict(comment, "comment")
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
        if macro or field_updates:
            updated = apply_field_updates(ticket, merged_macro_updates(macro, field_updates))
            # The save moved the ticket on; the message goes out from the saved state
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


def _as_dict(value: str | dict | None, name: str) -> dict | None:
    if value in (None, ""):
        return None
    if isinstance(value, str):
        value = frappe.parse_json(value)
    if not isinstance(value, dict):
        frappe.throw(_("{0} must be an object.").format(name))
    return value


BULK_MACRO_CHUNK_SIZE = 100


@frappe.whitelist(methods=["POST"])
def apply_macro_bulk(macro_name: str, ticket_ids: str | list[str | int], bulk_id: str | None = None) -> dict:
    """Enqueue bulk macro application as background jobs and return immediately."""
    if not is_agent():
        frappe.throw(_("Only agents can apply macros."), frappe.PermissionError)

    if isinstance(ticket_ids, str):
        ticket_ids = frappe.parse_json(ticket_ids)

    if not isinstance(ticket_ids, list):
        frappe.throw(
            _("ticket_ids must be a list of ticket IDs."),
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

    chunks = [list(c) for c in frappe.utils.create_batch(normalized_ticket_ids, BULK_MACRO_CHUNK_SIZE)]
    frappe.db.commit()  # nosemgrep

    bulk_id = bulk_id or frappe.generate_hash(length=12)

    for chunk in chunks:
        frappe.enqueue(
            "frappe_helpdesk_extended.rules.macros._process_macro_chunk",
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


def _process_macro_chunk(
    macro_name: str,
    ticket_ids: list[str],
    user: str | None = None,
    bulk_id: str | None = None,
) -> None:
    """Background job: apply macro to a chunk of tickets."""
    if user:
        frappe.set_user(user)  # nosemgrep: frappe-semgrep.rules.security.frappe-setuser

    failed_ticket_ids = []
    try:
        macro = frappe.get_doc(names.MACRO, macro_name)

        for idx, ticket_id in enumerate(ticket_ids):
            savepoint = f"hdx_macro_bulk_{frappe.generate_hash(length=8)}"
            frappe.db.savepoint(savepoint)
            try:
                ticket = frappe.get_doc("HD Ticket", ticket_id)
                ticket.check_permission("write")
                _apply_macro_to_ticket(macro=macro, ticket=ticket, source="macro_bulk")
                frappe.db.release_savepoint(savepoint)
            except Exception:
                frappe.db.rollback(save_point=savepoint)
                failed_ticket_ids.append(ticket_id)
                frappe.log_error(
                    title=f"Bulk macro failed for ticket {ticket_id}",
                    message=frappe.get_traceback(),
                )

            if idx and idx % 50 == 0:
                frappe.db.commit()  # nosemgrep

        frappe.db.commit()  # nosemgrep
    except Exception:
        # chunk-level failure, e.g. macro fetch — mark the whole chunk failed
        frappe.log_error(
            title=f"Bulk macro chunk failed for {macro_name}",
            message=frappe.get_traceback(),
        )
        failed_ticket_ids = list(ticket_ids)

    if user and bulk_id:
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

    import gc

    gc.collect()


@frappe.whitelist(methods=["GET", "POST"])
@frappe.read_only()
def get_macro_actions(macro_name: str) -> dict:
    """Return field actions for a macro without requiring an existing ticket.

    Used when applying a macro on the new-ticket form where no ticket ID
    exists yet. Only returns non-special field actions (those that map
    directly to HD Ticket fields).

    Args:
        macro_name: Name of the HDX Macro document.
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
                    "label": SPECIAL_FIELD_LABELS["_assignee"],
                    "fieldtype": "Link",
                    "options": "HD Agent",
                    "value": action.value,
                }
            )
            continue
        if field_name in SPECIAL_MACRO_FIELDS or _registered_field(field_name)[0]:
            continue

        meta_field = ticket_meta.get_field(field_name)
        actions.append(
            {
                "field": field_name,
                "label": (meta_field.label if meta_field else None) or field_name,
                "fieldtype": (meta_field.fieldtype if meta_field else None) or "Data",
                "options": meta_field.options if meta_field else None,
                "value": action.value,
            }
        )

    response = macro.response if macro.has_response and macro.response else None

    macro_attachments = frappe.get_all(
        "File",
        filters={"attached_to_doctype": names.MACRO, "attached_to_name": macro.name},
        fields=["name", "file_name", "file_url"],
    )

    return {
        "actions": actions,
        "response": response,
        "response_type": macro.response_type or "Communication",
        "attachments": macro_attachments,
    }
