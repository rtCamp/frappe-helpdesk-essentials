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

import frappe
from frappe.model import default_fields

_logger = frappe.logger("helpdesk_extended")


def _call_hooks(hook: str, *args, **kwargs) -> list:
	results = []
	for path in frappe.get_hooks(hook):
		results.extend(frappe.get_attr(path)(*args, **kwargs) or [])
	return results


def view_filterable_fields(doctype: str, show_customer_portal_fields: bool = False) -> list[dict]:
	return _call_hooks(
		"hdx_view_filterable_fields", doctype, show_customer_portal_fields=show_customer_portal_fields
	)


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


def _conditions(filters) -> list:
	"""Filters as a list of conditions, which is the only shape that can carry a subquery criterion."""
	if isinstance(filters, dict):
		return [
			[field, value[0], value[1]]
			if isinstance(value, list | tuple) and len(value) == 2
			else [field, "=", value]
			for field, value in filters.items()
		]
	return list(filters or [])


def _condition_field(condition, doctype):
	"""The fieldname a [field, op, value] or [doctype, field, op, value] condition filters on."""
	if not isinstance(condition, list | tuple):
		return None
	if len(condition) == 3:
		return condition[0]
	if len(condition) == 4 and condition[0] == doctype:
		return condition[1]
	return None


def resolve_view_filters(doctype: str, filters):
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
		source = frappe.qb.get_query(
			spec["source_doctype"], fields=[spec["link_field"]], filters=source_filters
		)
		kept.append(table.name.isin(source))
	return kept
