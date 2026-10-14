"""Registries other parts of the app (and client apps) extend through hooks.

View filters:

- `hdx_view_filterable_fields`: dotted paths to `fn(doctype, show_customer_portal_fields=False) -> list[dict]`,
  extra entries for the list filter picker in stock's shape ({fieldname, fieldtype, label, options}).
- `hdx_view_filter_resolvers`: dotted paths to `fn(doctype) -> list[dict]`, each spec
  {"keys": {view key: source fieldname}, "source_doctype": str, "link_field": str}. A filter on a view key
  becomes `name IN (SELECT link_field FROM source_doctype WHERE <the filters on the source fields>)`.

Every hook is called in installed-app order. A fieldname or key that is already taken (by the doctype or an
earlier hook) is skipped and logged, so stock and earlier apps win.
"""

from typing import Any

import frappe
from frappe.model import default_fields
from frappe.model.document import Document

from frappe_helpdesk_extended.common.local import local

_logger = frappe.logger("frappe_helpdesk_extended")


def _call_hooks(hook: str, *args: Any, **kwargs: Any) -> list:
    results = []
    for path in frappe.get_hooks(hook):
        results.extend(frappe.get_attr(path)(*args, **kwargs) or [])
    return results


def view_filterable_fields(doctype: str, show_customer_portal_fields: bool = False) -> list[dict]:
    return _call_hooks("hdx_view_filterable_fields", doctype, show_customer_portal_fields=show_customer_portal_fields)


def view_filter_resolvers(doctype: str) -> dict[str, tuple[dict, str]]:
    """{view key: (spec, source fieldname)} for `doctype`."""
    meta = frappe.get_meta(doctype)
    resolvers = {}
    for spec in _call_hooks("hdx_view_filter_resolvers", doctype):
        for key, source_field in (spec.get("keys") or {}).items():
            if key in resolvers or meta.has_field(key) or key in default_fields:
                _logger.warning(f"view filter key {key!r} for {doctype} is already taken; skipped")
                continue
            resolvers[key] = (spec, source_field)
    return resolvers


def _conditions(filters: dict | list | tuple | None) -> list:
    """Filters as a list of conditions, which is the only shape that can carry a subquery criterion."""
    if isinstance(filters, dict):
        return [
            [field, value[0], value[1]] if isinstance(value, list | tuple) and len(value) == 2 else [field, "=", value]
            for field, value in filters.items()
        ]
    return list(filters or [])


def _condition_field(condition: Any, doctype: str) -> str | None:
    """The fieldname a [field, op, value] or [doctype, field, op, value] condition filters on."""
    if not isinstance(condition, list | tuple):
        return None
    if len(condition) == 3:
        return condition[0]
    if len(condition) == 4 and condition[0] == doctype:
        return condition[1]
    return None


def resolve_view_filters(doctype: str, filters: dict | list | None) -> dict | list | None:
    """Replace registered view keys in `filters` with `name IN (subquery)` criteria.

    Returns `filters` untouched when it names no registered key, so stock sees exactly what it would have.
    """
    if not filters:
        return filters
    resolvers = view_filter_resolvers(doctype)
    if not resolvers:
        return filters

    conditions = _conditions(filters)
    if not any(_condition_field(c, doctype) in resolvers for c in conditions):
        return filters

    kept, by_spec = [], {}
    for condition in conditions:
        field = _condition_field(condition, doctype)
        if field not in resolvers:
            kept.append(condition)
            continue
        spec, source_field = resolvers[field]
        operator, value = condition[-2], condition[-1]
        by_spec.setdefault(id(spec), (spec, []))[1].append([source_field, operator, value])

    table = frappe.qb.DocType(doctype)
    for spec, source_filters in by_spec.values():
        source = frappe.qb.get_query(spec["source_doctype"], fields=[spec["link_field"]], filters=source_filters)
        kept.append(table.name.isin(source))
    return kept


# Rules ------------------------------------------------------------------------
#
# - `hdx_rule_conditions` / `hdx_rule_actions`: fn() -> list[dict], each {"category", "label", "contexts",
#   "fields", "evaluate" | "apply", optional "sql" / "validate"} (dotted paths). Ticket, Requester,
#   Current User and Notify By are built in and cannot be replaced.
# - `hdx_on_rules_applied`: fn(ticket, *, source, event, fired, changes, previous), after a rule run wrote
#   something. Errors are logged, never raised.
# - `hdx_defer_created_pass`: fn(ticket) -> bool; any True holds the "created" trigger pass back.
# - `hdx_macro_fields`: fn() -> list[dict] {"prefix", "fields", "read_only", "validate", "apply",
#   optional "current_value"}.
# - `hdx_macro_before_apply`: fn(ticket, *, macro=None, field_updates=None, source="macro"); raise to block.

CORE_RULE_CATEGORIES = frozenset({"Ticket", "Requester", "Current User", "Notify By"})


def _by_category(hook: str) -> dict[str, dict]:
    cache = local("hdx_rule_registry", dict)
    if hook not in cache:
        entries = {}
        for entry in _call_hooks(hook):
            category = entry.get("category")
            if not category or category in CORE_RULE_CATEGORIES or category in entries:
                _logger.warning(f"{hook}: category {category!r} is built in or already registered; skipped")
                continue
            entries[category] = entry
        cache[hook] = entries
    return cache[hook]


def rule_conditions() -> dict[str, dict]:
    return _by_category("hdx_rule_conditions")


def rule_condition(category: str) -> dict | None:
    return rule_conditions().get(category)


def rule_actions() -> dict[str, dict]:
    return _by_category("hdx_rule_actions")


def rule_action(category: str) -> dict | None:
    return rule_actions().get(category)


def clear_rule_registry() -> None:
    frappe.local.hdx_rule_registry = None


def on_rules_applied(ticket: Document, **kwargs: Any) -> None:
    for path in frappe.get_hooks("hdx_on_rules_applied"):
        try:
            frappe.get_attr(path)(ticket, **kwargs)
        except Exception:
            frappe.log_error(title=f"hdx_on_rules_applied handler {path} failed", message=frappe.get_traceback())


def defer_created_pass(ticket: Document) -> bool:
    """Whether any app holds this ticket's "created" pass back. Every handler is asked."""
    results = [bool(frappe.get_attr(path)(ticket)) for path in frappe.get_hooks("hdx_defer_created_pass")]
    return any(results)


def macro_fields() -> list[dict]:
    entries, prefixes = [], set()
    for entry in _call_hooks("hdx_macro_fields"):
        prefix = entry.get("prefix")
        if not prefix or prefix in prefixes:
            _logger.warning(f"hdx_macro_fields: prefix {prefix!r} missing or already registered; skipped")
            continue
        prefixes.add(prefix)
        entries.append(entry)
    return entries


def macro_before_apply(ticket: Document, **kwargs: Any) -> None:
    for path in frappe.get_hooks("hdx_macro_before_apply"):
        frappe.get_attr(path)(ticket, **kwargs)
