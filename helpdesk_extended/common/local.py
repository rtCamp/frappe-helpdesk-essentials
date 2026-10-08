"""Request-scoped state on frappe.local."""

import frappe


def local(name: str, factory):
	"""frappe.local.<name>, created with `factory()` the first time it is asked for in a request."""
	value = getattr(frappe.local, name, None)
	if value is None:
		value = factory()
		setattr(frappe.local, name, value)
	return value
