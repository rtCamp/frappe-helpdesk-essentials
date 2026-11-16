"""App hooks that let other modules and apps take part in rules and macros.

- `hdx_defer_created_pass`: fn(ticket) returning bool. Any True holds the "created" trigger pass back.
- `hdx_macro_before_apply`: fn(ticket, *, macro=None, field_updates=None, source="macro"). Raise to block.
  `source` is "macro" (one ticket), "macro_bulk" (a bulk run) or "submit" (a staged macro saved with the ticket).

Handlers are called in installed-app order.
"""

from typing import Any

import frappe
from frappe.model.document import Document


def defer_created_pass(ticket: Document) -> bool:
    """Whether any app holds this ticket's "created" pass back.

    Every handler is called, not just up to the first True.
    """
    results = [bool(frappe.get_attr(path)(ticket)) for path in frappe.get_hooks("hdx_defer_created_pass")]
    return any(results)


def macro_before_apply(ticket: Document, **kwargs: Any) -> None:
    for path in frappe.get_hooks("hdx_macro_before_apply"):
        frappe.get_attr(path)(ticket, **kwargs)
