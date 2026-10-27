"""Tag helpers for HD Tickets.

A ticket's tags live in its ``_user_tags`` CSV field, which rules read, and in ``Tag Link`` rows, which stock
Helpdesk and Frappe use to list and count documents by tag. Every write here keeps both in step
(``sync_tag_links``). The ``Tag`` master is created as needed.
"""

from __future__ import annotations

from collections.abc import Iterable

import frappe
from frappe.model.document import Document


def tags_csv(tags: Iterable[str]) -> str:
    """Deduplicated, sorted, comma-separated tag string."""
    return ",".join(sorted({tag.strip() for tag in tags if tag.strip()}))


def parse_doc_name(doc: Document | str | int) -> str | int:
    """The name of a doc, or the name itself."""
    return doc if isinstance(doc, str | int) else doc.name


def get_doctype_tags(doctype: str, docname: Document | str | int) -> set[str]:
    """The doc's tags, read from ``_user_tags`` in the database rather than the in-memory doc."""
    name = parse_doc_name(docname)
    raw = frappe.db.get_value(doctype, name, "_user_tags") or ""
    return {tag.strip() for tag in raw.split(",") if tag.strip()}


def ensure_tag_master(tag: str, color: str | None = None) -> None:
    """Create the Tag master if absent, safe for concurrent callers.

    ``color`` applies on creation only, as in frappe's update_tags, so re-adding a tag never repaints it for
    every other ticket carrying it.
    """
    doc = {"doctype": "Tag", "name": tag}
    if color:
        doc["color"] = color
    # Rules and macros run as the acting user, who may not create Tag masters; the tag name came from a
    # manager-configured rule or macro, or a ticket write the caller already permitted.
    frappe.get_doc(doc).insert(ignore_permissions=True, ignore_if_duplicate=True)


def sync_tag_links(doctype: str, docname: Document | str | int, tags: Iterable[str]) -> None:
    """Make the doc's ``Tag Link`` rows match ``tags``, as frappe's own ``update_tags`` does.

    Rows written here start no trigger run of their own (``tag_link_changed`` skips them): the caller's
    ``_user_tags`` write is the change rules react to.
    """
    name = parse_doc_name(docname)
    wanted = {tag.strip() for tag in tags if tag and tag.strip()}
    existing = set(frappe.get_all("Tag Link", filters={"document_type": doctype, "document_name": name}, pluck="tag"))
    added, removed = wanted - existing, existing - wanted
    if not (added or removed):
        return

    previous = frappe.flags.get("hdx_syncing_tag_links")
    frappe.flags.hdx_syncing_tag_links = True
    try:
        title = None
        for tag in sorted(added):
            ensure_tag_master(tag)
            if title is None:
                title_field = frappe.get_meta(doctype).get_title_field()
                title = str(frappe.db.get_value(doctype, name, title_field) or "") if title_field else ""
            # Mirrors the _user_tags write the caller already made, as frappe's own update_tags does.
            frappe.get_doc(
                {
                    "doctype": "Tag Link",
                    "document_type": doctype,
                    "document_name": name,
                    "title": title,
                    "tag": tag,
                }
            ).insert(ignore_permissions=True)
        if removed:
            frappe.db.delete(
                "Tag Link",
                {"document_type": doctype, "document_name": name, "tag": ["in", list(removed)]},
            )
    finally:
        frappe.flags.hdx_syncing_tag_links = previous


def add_tags(
    doctype: str,
    docname: Document | str | int,
    tags_value: str,
    _skip_triggers: bool = False,
    color: str | None = None,
) -> None:
    """Add tags to a doc, keeping the existing ones.

    ``color`` applies to Tag masters created here. Starts a trigger run on HD Tickets unless one is already
    running or ``_skip_triggers`` is set.
    """
    if not tags_value:
        return

    tag_list = [tag.strip() for tag in tags_value.split(",") if tag.strip()]
    if not tag_list:
        return

    for tag in tag_list:
        ensure_tag_master(tag, color=color)

    current = get_doctype_tags(doctype, docname)
    merged = current | set(tag_list)
    if merged == current:
        return

    name = parse_doc_name(docname)

    frappe.db.set_value(doctype, name, "_user_tags", tags_csv(merged), update_modified=False)
    sync_tag_links(doctype, name, merged)

    if not _skip_triggers and doctype == "HD Ticket":
        _fire_triggers_if_safe(name)


def remove_tags(doctype: str, docname: Document | str | int, tags_value: str, _skip_triggers: bool = False) -> None:
    """Remove tags from a doc, matching case-insensitively.

    Starts a trigger run on HD Tickets unless one is already running or ``_skip_triggers`` is set.
    """
    if not tags_value:
        return

    removal = {tag.strip().lower() for tag in tags_value.split(",") if tag.strip()}
    if not removal:
        return

    current = get_doctype_tags(doctype, docname)
    remaining = {tag for tag in current if tag.lower() not in removal}
    if remaining == current:
        return

    name = parse_doc_name(docname)
    frappe.db.set_value(doctype, name, "_user_tags", tags_csv(remaining), update_modified=False)
    sync_tag_links(doctype, name, remaining)

    if not _skip_triggers and doctype == "HD Ticket":
        _fire_triggers_if_safe(name)


def set_tags(doctype: str, docname: Document | str | int, tags_value: str, _skip_triggers: bool = False) -> None:
    """Replace the doc's tags with the given set.

    Does nothing, and starts no trigger run, when the set is unchanged. Otherwise starts a trigger run on HD
    Tickets unless one is already running or ``_skip_triggers`` is set.
    """
    new_tags = {tag.strip() for tag in (tags_value or "").split(",") if tag.strip()}

    if new_tags == get_doctype_tags(doctype, docname):
        return

    for tag in new_tags:
        ensure_tag_master(tag)

    name = parse_doc_name(docname)
    frappe.db.set_value(doctype, name, "_user_tags", tags_csv(new_tags), update_modified=False)
    sync_tag_links(doctype, name, new_tags)

    if not _skip_triggers and doctype == "HD Ticket":
        _fire_triggers_if_safe(name)


def _fire_triggers_if_safe(ticket: Document | str | int) -> None:
    """Run the "updated" pass on the ticket unless a trigger run is already in progress.

    The guard stops trigger actions that change tags from looping; process_triggers also runs each (ticket,
    event) pair once per request.
    """
    from frappe_helpdesk_extended.rules.triggers import is_processing, process_triggers

    ticket_name = parse_doc_name(ticket)
    if is_processing(ticket_name) or frappe.flags.get("hdx_in_rules"):
        return

    # Reloaded so the conditions see the tag write just made.
    process_triggers(frappe.get_doc("HD Ticket", ticket_name), event="updated")
