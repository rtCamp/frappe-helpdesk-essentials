"""Endpoints for the trigger list: categories, moving and ordering triggers."""

import json

import frappe
from frappe import _
from frappe.utils import cint

from frappe_helpdesk_extended.common.names import TRIGGER, TRIGGER_CATEGORY


@frappe.whitelist(methods=["POST"])
def delete_category(category: str) -> None:
    """Delete a trigger category and every trigger in it."""
    frappe.has_permission(TRIGGER_CATEGORY, "delete", throw=True)
    frappe.has_permission(TRIGGER, "delete", throw=True)
    if not frappe.db.exists(TRIGGER_CATEGORY, category):
        frappe.throw(_("Category {0} does not exist").format(category))
    trigger_names = frappe.get_all(TRIGGER, filters={"trigger_category": category}, pluck="name")
    for name in trigger_names:
        frappe.delete_doc(TRIGGER, name)
    frappe.delete_doc(TRIGGER_CATEGORY, category)


@frappe.whitelist(methods=["POST"])
def move_to_category(category: str, triggers: list[str]) -> None:
    """Move triggers to the end of another category, in the order given."""
    frappe.has_permission(TRIGGER, "write", throw=True)
    if isinstance(triggers, str):
        triggers = json.loads(triggers)
    if not frappe.db.exists(TRIGGER_CATEGORY, category):
        frappe.throw(_("Category {0} does not exist").format(category))
    _ensure_triggers_exist(triggers)

    last_trigger = frappe.get_all(
        TRIGGER,
        filters={"trigger_category": category, "name": ["not in", triggers]},
        fields=["trigger_order"],
        order_by="trigger_order DESC",
        limit=1,
    )
    next_order = cint(last_trigger[0].trigger_order) + 1 if last_trigger else 1

    for name in triggers:
        frappe.db.set_value(
            TRIGGER,
            name,
            {"trigger_category": category, "trigger_order": next_order},
            update_modified=True,
        )
        next_order += 1


@frappe.whitelist(methods=["POST"])
def merge_category(source: str, target: str) -> None:
    """Move every trigger of `source` into `target`, renumber them, and delete `source`."""
    frappe.has_permission(TRIGGER_CATEGORY, "delete", throw=True)
    frappe.has_permission(TRIGGER, "write", throw=True)
    if source == target:
        frappe.throw(_("Source and target category cannot be the same"))
    if not frappe.db.exists(TRIGGER_CATEGORY, source):
        frappe.throw(_("Source category does not exist"))
    if not frappe.db.exists(TRIGGER_CATEGORY, target):
        frappe.throw(_("Target category does not exist"))
    trigger_names = frappe.get_all(TRIGGER, filters={"trigger_category": source}, pluck="name")
    for name in trigger_names:
        frappe.db.set_value(TRIGGER, name, "trigger_category", target, update_modified=True)
    frappe.delete_doc(TRIGGER_CATEGORY, source)

    merged_triggers = frappe.get_all(
        TRIGGER,
        filters={"trigger_category": target},
        fields=["name", "trigger_order"],
        order_by="trigger_order ASC",
    )
    for position, trigger in enumerate(merged_triggers, start=1):
        frappe.db.set_value(TRIGGER, trigger.name, "trigger_order", position, update_modified=False)


@frappe.whitelist(methods=["POST"])
def reorder_triggers(data: list[dict]) -> None:
    """Set category_order on categories and trigger_order (and optionally trigger_category) on triggers.

    ``data`` is a list of ``{"id", "order", "triggers": [{"name", "order", "category"?}]}`` objects.
    """
    frappe.has_permission(TRIGGER, "write", throw=True)
    frappe.has_permission(TRIGGER_CATEGORY, "write", throw=True)

    if isinstance(data, str):
        data = json.loads(data)

    _ensure_categories_exist(
        [category.get("id") for category in data if category.get("id")]
        + [
            trigger.get("category")
            for category in data
            for trigger in category.get("triggers", [])
            if trigger.get("category")
        ]
    )
    _ensure_triggers_exist(
        [trigger.get("name") for category in data for trigger in category.get("triggers", []) if trigger.get("name")]
    )

    for category in data:
        category_id = category.get("id")
        category_order = category.get("order")
        if category_id and category_order is not None:
            frappe.db.set_value(
                TRIGGER_CATEGORY,
                category_id,
                "category_order",
                cint(category_order),
                update_modified=False,
            )
        for trigger in category.get("triggers", []):
            trigger_name = trigger.get("name")
            trigger_order = trigger.get("order")
            trigger_category = trigger.get("category")
            if trigger_name and trigger_order is not None:
                update_fields = {"trigger_order": cint(trigger_order)}
                if trigger_category:
                    update_fields["trigger_category"] = trigger_category
                frappe.db.set_value(
                    TRIGGER,
                    trigger_name,
                    update_fields,
                    update_modified=False,
                )


@frappe.whitelist(methods=["GET"])
@frappe.read_only()
def get_triggers_ordered() -> list[dict]:
    """Return all trigger categories with their triggers, sorted by order, for the reorder UI."""
    frappe.has_permission(TRIGGER, "read", throw=True)

    categories = frappe.get_all(
        TRIGGER_CATEGORY,
        fields=["name", "category_name", "category_order"],
        order_by="category_order ASC",
    )

    triggers = frappe.get_all(
        TRIGGER,
        fields=["name", "trigger_name", "trigger_category", "trigger_order", "disabled"],
        order_by="trigger_order ASC",
    )

    triggers_by_category: dict[str, list] = {}
    for trigger in triggers:
        triggers_by_category.setdefault(trigger.trigger_category or "", []).append(trigger)

    result = [
        {
            "id": category.name,
            "label": category.category_name,
            "order": category.category_order,
            "triggers": triggers_by_category.get(category.name, []),
        }
        for category in categories
    ]

    uncategorised = triggers_by_category.get("", [])
    if uncategorised:
        result.append(
            {
                "id": "",
                "label": _("Uncategorised"),
                "order": len(result) + 1,
                "triggers": uncategorised,
            }
        )

    return result


def _ensure_triggers_exist(trigger_names: list[str]) -> None:
    if not trigger_names:
        return
    missing = set(trigger_names) - set(frappe.get_all(TRIGGER, {"name": ("in", trigger_names)}, pluck="name"))
    if missing:
        frappe.throw(_("Trigger {0} does not exist").format(", ".join(sorted(missing))))


def _ensure_categories_exist(category_names: list[str]) -> None:
    if not category_names:
        return
    missing = set(category_names) - set(
        frappe.get_all(TRIGGER_CATEGORY, {"name": ("in", category_names)}, pluck="name")
    )
    if missing:
        frappe.throw(_("Category {0} does not exist").format(", ".join(sorted(missing))))
