"""Utility functions for managing HD Ticket tags.

All tag state is stored exclusively in the ``_user_tags`` CSV field on HD Ticket.
The ``Tag`` master doctype is still used for autocomplete / global tag listing.
``Tag Link`` records are NOT created or deleted by this module.
"""

from __future__ import annotations

from collections.abc import Iterable

import frappe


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


def parse_doc_name(doc) -> str | int:
	"""Accept either a doc or a name string and return the name."""
	return doc if (isinstance(doc, str) or isinstance(doc, int)) else doc.name


def get_doctype_tags(doctype, docname) -> set[str]:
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
	frappe.get_doc(doc).insert(ignore_permissions=True, ignore_if_duplicate=True)


def add_tags(
	doctype, docname, tags_value: str, _skip_triggers: bool = False, color: str | None = None
) -> None:
	"""Add tags to a doc without duplicating existing ones.

	Writes to ``_user_tags`` only — no ``Tag Link`` rows are created.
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

	if not _skip_triggers and doctype == "HD Ticket":
		_fire_triggers_if_safe(name)


def remove_tags(doctype, docname, tags_value: str, _skip_triggers: bool = False) -> None:
	"""Remove tags from a doc.

	Writes to ``_user_tags`` only — no ``Tag Link`` rows are deleted.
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

	if not _skip_triggers and doctype == "HD Ticket":
		_fire_triggers_if_safe(name)


def set_tags(doctype, docname, tags_value: str, _skip_triggers: bool = False) -> None:
	"""Replace all existing tags on the doc with the given set.

	Writes to ``_user_tags`` only — no ``Tag Link`` rows are created or deleted.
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

	if not _skip_triggers and doctype == "HD Ticket":
		_fire_triggers_if_safe(name)


def _fire_triggers_if_safe(ticket) -> None:
	"""Call process_triggers on the ticket unless already inside a trigger cycle.

	Uses the same re-entrancy guards as the Tag Link doc event handlers so that
	trigger actions that add/remove tags do not cause infinite loops.
	process_triggers itself also deduplicates (ticket, event) pairs per request,
	so repeated calls within the same HTTP request are harmless no-ops.
	"""
	ticket_name = parse_doc_name(ticket)

	from helpdesk_extended.rules.triggers import is_processing, process_triggers

	# Skip if already processing triggers for this ticket, or inside any trigger cycle
	if is_processing(ticket_name) or frappe.flags.get("hdx_in_rules"):
		return

	# Reload to get fresh committed state before evaluating trigger conditions
	process_triggers(frappe.get_doc("HD Ticket", ticket_name), event="updated")
