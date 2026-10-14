"""Endpoints for the trigger list: categories, moving and ordering triggers."""

import frappe
from frappe import _

from frappe_helpdesk_extended.common.names import TRIGGER, TRIGGER_CATEGORY


@frappe.whitelist(methods=["POST"])
def delete_category(category: str) -> None:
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
    frappe.has_permission(TRIGGER, "write", throw=True)
    if not frappe.db.exists(TRIGGER_CATEGORY, category):
        frappe.throw(_("Category {0} does not exist").format(category))

    last_trigger = frappe.get_all(
        TRIGGER,
        filters={"trigger_category": category, "name": ["not in", triggers]},
        fields=["trigger_order"],
        order_by="trigger_order DESC",
        limit=1,
    )
    next_order = int(last_trigger[0].trigger_order or 0) + 1 if last_trigger else 1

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
    frappe.has_permission(TRIGGER_CATEGORY, "delete", throw=True)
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
    for i, t in enumerate(merged_triggers, start=1):
        frappe.db.set_value(TRIGGER, t.name, "trigger_order", i, update_modified=False)


@frappe.whitelist(methods=["POST"])
def reorder_triggers(data: list[dict]) -> None:
    """Bulk-update category_order on categories and trigger_order on triggers.

    Expects a list of category objects:
    [
        {
            "id": "<category_name>",
            "order": 1,
            "triggers": [{"name": "<trigger_name>", "order": 1}, ...]
        },
        ...
    ]
    """
    frappe.has_permission(TRIGGER, "write", throw=True)
    frappe.has_permission(TRIGGER_CATEGORY, "write", throw=True)

    if isinstance(data, str):
        import json

        data = json.loads(data)

    for cat in data:
        category_id = cat.get("id")
        category_order = cat.get("order")
        if category_id and category_order is not None:
            frappe.db.set_value(
                TRIGGER_CATEGORY,
                category_id,
                "category_order",
                int(category_order),
                update_modified=False,
            )
        for trigger in cat.get("triggers", []):
            trigger_name = trigger.get("name")
            trigger_order = trigger.get("order")
            trigger_category = trigger.get("category")
            if trigger_name and trigger_order is not None:
                update_fields = {"trigger_order": int(trigger_order)}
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
    for t in triggers:
        key = t.trigger_category or ""
        triggers_by_category.setdefault(key, []).append(t)

    result = []
    for cat in categories:
        result.append(
            {
                "id": cat.name,
                "label": cat.category_name,
                "order": cat.category_order,
                "triggers": triggers_by_category.get(cat.name, []),
            }
        )

    # Append uncategorised triggers at the end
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
