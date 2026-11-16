"""Tag helpers for HD Tickets.

A ticket's tags live in its ``_user_tags`` CSV field, which rules read, and in ``Tag Link`` rows, which stock
Helpdesk and Frappe use to list and count documents by tag. Every write here keeps both in step
(``apply_tag_changes``). The ``Tag`` master is created as needed.
"""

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


def apply_tag_changes(
    doctype: str, docname: Document | str | int, add: Iterable[str] = (), remove: Iterable[str] = ()
) -> bool:
    """Add and remove tags on a doc; whether its tags changed.

    The stored tags are read with a row lock and only this change is applied to them, so a tag another request
    wrote meanwhile is kept, and two writers never insert the same ``Tag Link`` twice. Tags match
    case-insensitively: adding ``VIP`` to a doc tagged ``vip`` changes nothing.

    The ``Tag Link`` rows written here start no trigger run of their own (``tag_link_changed`` skips them):
    the caller decides whether this change runs rules.
    """
    name = parse_doc_name(docname)
    raw = frappe.db.get_value(doctype, name, "_user_tags", for_update=True) or ""
    current = {tag.strip() for tag in raw.split(",") if tag.strip()}

    removal = {tag.strip().lower() for tag in remove if tag and tag.strip()}
    kept = {tag for tag in current if tag.lower() not in removal}
    present = {tag.lower() for tag in kept}
    added: set[str] = set()
    for tag in add:
        tag = (tag or "").strip()
        if tag and tag.lower() not in present:
            added.add(tag)
            present.add(tag.lower())
    removed = current - kept
    if not (added or removed):
        return False

    frappe.db.set_value(doctype, name, "_user_tags", tags_csv(kept | added), update_modified=False)
    _write_tag_links(doctype, name, added, removed)
    return True


def _write_tag_links(doctype: str, name: str | int, added: set[str], removed: set[str]) -> None:
    """Mirror a ``_user_tags`` change in ``Tag Link``, as frappe's own update_tags does."""
    previous = frappe.flags.get("hdx_syncing_tag_links")
    frappe.flags.hdx_syncing_tag_links = True
    try:
        title = None
        for tag in sorted(added):
            ensure_tag_master(tag)
            if frappe.db.exists("Tag Link", {"document_type": doctype, "document_name": name, "tag": tag}):
                continue
            if title is None:
                title_field = frappe.get_meta(doctype).get_title_field()
                title = str(frappe.db.get_value(doctype, name, title_field) or "") if title_field else ""
            link = frappe.get_doc(
                {"doctype": "Tag Link", "document_type": doctype, "document_name": name, "title": title, "tag": tag}
            )
            # The Tag exists (ensure_tag_master), but one a concurrent request just created can be invisible
            # to this transaction's snapshot, and the link check would fail the whole write.
            link.flags.ignore_links = True
            link.insert(ignore_permissions=True)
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
    tag_list = [tag.strip() for tag in (tags_value or "").split(",") if tag.strip()]
    if not tag_list:
        return
    for tag in tag_list:
        ensure_tag_master(tag, color=color)
    _changed(doctype, docname, _skip_triggers, add=tag_list)


def remove_tags(doctype: str, docname: Document | str | int, tags_value: str, _skip_triggers: bool = False) -> None:
    """Remove tags from a doc, matching case-insensitively.

    Starts a trigger run on HD Tickets unless one is already running or ``_skip_triggers`` is set.
    """
    removal = [tag.strip() for tag in (tags_value or "").split(",") if tag.strip()]
    if removal:
        _changed(doctype, docname, _skip_triggers, remove=removal)


def set_tags(doctype: str, docname: Document | str | int, tags_value: str, _skip_triggers: bool = False) -> None:
    """Replace the doc's tags with the given set.

    Does nothing, and starts no trigger run, when the set is unchanged. Otherwise starts a trigger run on HD
    Tickets unless one is already running or ``_skip_triggers`` is set.
    """
    new_tags = {tag.strip() for tag in (tags_value or "").split(",") if tag.strip()}
    current = get_doctype_tags(doctype, docname)
    wanted = {tag.lower() for tag in new_tags}
    _changed(
        doctype,
        docname,
        _skip_triggers,
        add=new_tags,
        remove=[tag for tag in current if tag.lower() not in wanted],
    )


def _changed(
    doctype: str,
    docname: Document | str | int,
    skip_triggers: bool,
    add: Iterable[str] = (),
    remove: Iterable[str] = (),
) -> None:
    changed = apply_tag_changes(doctype, docname, add=add, remove=remove)
    if changed and not skip_triggers and doctype == "HD Ticket":
        _fire_triggers_if_safe(parse_doc_name(docname))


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
