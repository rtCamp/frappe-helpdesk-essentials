"""Save-time checks shared by triggers and automations."""

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import strip_html_tags

from frappe_helpdesk_extended.common import registry


def validate_actions(doc: Document) -> None:
    """Each action row has what its category needs to run."""
    for action in doc.actions:
        if action.sub_category in ("_autoreply", "_add_comment"):
            if not strip_html_tags(action.message or "").strip():
                frappe.throw(_("Message is required for {0} action").format(action.sub_category))
        if action.category == "Notify By" and action.sub_category and action.value:
            if not strip_html_tags(action.message or "").strip():
                frappe.throw(_("Message is required for Notify By action"))
            if not (action.subject or "").strip():
                frappe.throw(_("Subject is required for Notify By action"))
        entry = registry.rule_action(action.category) if action.category else None
        if entry and entry.get("validate"):
            frappe.get_attr(entry["validate"])(action)
