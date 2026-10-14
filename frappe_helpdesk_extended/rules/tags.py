"""Utility functions for managing HD Ticket tags.

A ticket's tags live in its ``_user_tags`` CSV field, which rules read, and in ``Tag Link`` rows, which stock
Helpdesk and Frappe use to list and count documents by tag. Every write here keeps both in step
(``sync_tag_links``). The ``Tag`` master is created as needed.
"""

from __future__ import annotations

from collections.abc import Iterable

import frappe
from frappe.model.document import Document


def tags_csv(tags: Iterable[str]) -> str:
    """Return a stable, deduplicated, sorted comma-separated tag string."""
    seen: set[str] = set()
    clean: list[str] = []
    for t in tags:
        t = t.strip()
        if t and t not in seen:
            seen.add(t)
            clean.append(t)
    return ",".join(sorted(clean))


def parse_doc_name(doc: Document | str | int) -> str | int:
    """Accept either a doc or a name string and return the name."""
    return doc if (isinstance(doc, str) or isinstance(doc, int)) else doc.name


def get_doctype_tags(doctype: str, docname: Document | str | int) -> set[str]:
    """Return the current tags for a doc as a set of strings.

    Reads ``_user_tags`` from the database to always reflect committed state.
    Accepts a doc (anything with a ``.name`` attribute) or a bare name string.
    """
    name = parse_doc_name(docname)
    raw = frappe.db.get_value(doctype, name, "_user_tags") or ""
    return {t.strip() for t in raw.split(",") if t.strip()}


def ensure_tag_master(tag: str, color: str | None = None) -> None:
    """Create the Tag master record if absent, safe for concurrent callers.

    ``color`` is applied on creation only, matching upstream's update_tags: an
    existing Tag keeps whatever colour it already has, so re-adding a tag never
    silently repaints it for every other ticket carrying it.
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
    wanted = {t.strip() for t in tags if t and t.strip()}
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
    """Add tags to a doc without duplicating existing ones.

    Writes ``_user_tags`` and the matching ``Tag Link`` rows.
    Creates ``Tag`` master records as needed, applying ``color`` to any that
    have to be created.
    Fires ``process_triggers`` unless already inside an active trigger cycle
    or ``_skip_triggers`` is explicitly set to True.
    """
    if not tags_value:
        return

    tag_list = [t.strip() for t in tags_value.split(",") if t.strip()]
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
    """Remove tags from a doc.

    Writes ``_user_tags`` and deletes the matching ``Tag Link`` rows.
    Fires ``process_triggers`` unless already inside an active trigger cycle
    or ``_skip_triggers`` is explicitly set to True.
    """
    if not tags_value:
        return

    removal = {t.strip().lower() for t in tags_value.split(",") if t.strip()}
    if not removal:
        return

    current = get_doctype_tags(doctype, docname)
    remaining = {t for t in current if t.lower() not in removal}
    if remaining == current:
        return

    name = parse_doc_name(docname)
    frappe.db.set_value(doctype, name, "_user_tags", tags_csv(remaining), update_modified=False)
    sync_tag_links(doctype, name, remaining)

    if not _skip_triggers and doctype == "HD Ticket":
        _fire_triggers_if_safe(name)


def set_tags(doctype: str, docname: Document | str | int, tags_value: str, _skip_triggers: bool = False) -> None:
    """Replace all existing tags on the doc with the given set.

    Writes ``_user_tags`` and the matching ``Tag Link`` rows.
    Creates ``Tag`` master records as needed.
    Fires ``process_triggers`` unless already inside an active trigger cycle
    or ``_skip_triggers`` is explicitly set to True.
    No-ops (including trigger suppression) when the new set equals the current one.
    """
    new_tags = {t.strip() for t in (tags_value or "").split(",") if t.strip()}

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
    """Call process_triggers on the ticket unless already inside a trigger cycle.

    Uses the same re-entrancy guards as the Tag Link doc event handlers so that
    trigger actions that add/remove tags do not cause infinite loops.
    process_triggers itself also deduplicates (ticket, event) pairs per request,
    so repeated calls within the same HTTP request are harmless no-ops.
    """
    ticket_name = parse_doc_name(ticket)

    from frappe_helpdesk_extended.rules.triggers import is_processing, process_triggers

    # Skip if already processing triggers for this ticket, or inside any trigger cycle
    if is_processing(ticket_name) or frappe.flags.get("hdx_in_rules"):
        return

    # Reload to get fresh committed state before evaluating trigger conditions
    process_triggers(frappe.get_doc("HD Ticket", ticket_name), event="updated")
