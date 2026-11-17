"""Sandboxed Jinja rendering for user-authored templates (macros, triggers, automations).

User and Contact data is exposed only through an allowlist of fields.
"""

from typing import Any, Self

import frappe
from frappe.model.document import Document
from frappe.utils.jinja import set_filters
from frappe.utils.safe_exec import UNSAFE_ATTRIBUTES
from jinja2 import ChainableUndefined, Environment
from jinja2.sandbox import SandboxedEnvironment

from frappe_helpdesk_essentials.common.local import local

# As Frappe's own sandbox: string formatting stays available to templates.
_BLOCKED_ATTRIBUTES = UNSAFE_ATTRIBUTES - {"format", "format_map"}


class _RestrictedEnvironment(SandboxedEnvironment):
    def is_safe_attribute(self, obj: Any, attr: str, value: Any) -> bool:
        return attr not in _BLOCKED_ATTRIBUTES and super().is_safe_attribute(obj, attr, value)


class _SilentUndefined(ChainableUndefined):
    """Undefined that also swallows calls.

    `ChainableUndefined` handles attribute chains such as `{{ frappe.foo.bar }}` but still raises when the
    undefined value is called, e.g. `{{ frappe.get_doc("User", "x") }}`. Returning itself from `__call__`
    makes the whole expression render as an empty string.
    """

    def __call__(self, *args: Any, **kwargs: Any) -> Self:
        return self


# Fields safe to expose in outgoing templates, common to User and Contact; safe_fields() skips the ones a
# doctype does not have.
ALLOWED_FIELDS = frozenset(
    {
        "first_name",
        "last_name",
        "middle_name",
        "full_name",
        "username",
        "email",
        "email_id",
        "mobile_no",
        "phone",
        "gender",
        "language",
        "time_zone",
    }
)


def safe_fields(doctype: str) -> list[str]:
    """Field names of `doctype` that are in the allowlist."""
    meta = frappe.get_meta(doctype)
    return [field.fieldname for field in meta.fields if field.fieldname in ALLOWED_FIELDS]


def _get_restricted_jenv() -> Environment:
    """A sandboxed Jinja environment for user-authored templates, cached per request.

    It has Frappe's attribute blocklist and filters, but none of `get_safe_globals()` (`frappe.get_doc`,
    `frappe.call`, `frappe.sendmail`, `frappe.qb` and more), no Jinja hooks, and no template loader, so a
    template can neither call into Frappe nor include files.
    """
    return local("hdx_restricted_jenv", _new_restricted_jenv)


def _new_restricted_jenv() -> Environment:
    jenv = _RestrictedEnvironment(undefined=_SilentUndefined, cache_size=32)
    set_filters(jenv)
    return jenv


def restricted_render_template(template_string: str, context: dict) -> str:
    """Render a user-authored template in the restricted environment; not meant for system templates."""
    if not template_string or ("{" not in template_string and "%" not in template_string):
        return template_string or ""

    return _get_restricted_jenv().from_string(template_string).render(context)


def safe_user_dict(user_name: str | None) -> dict:
    """A User's allowlisted fields, plus its name, for use in templates."""
    if not user_name:
        return {}
    user = frappe.get_cached_doc("User", user_name)
    values = {fieldname: user.get(fieldname) for fieldname in safe_fields("User") if user.get(fieldname) is not None}
    values["name"] = user.name
    return values


def safe_ticket_dict(ticket: Document | dict) -> dict:
    """An HD Ticket as a plain dict for templates.

    Every field is readable; writes to sensitive fields are blocked separately (`SENSITIVE_MACRO_FIELDS` in
    hdx_macro.py and the action pickers in the frontend).
    """
    data = ticket if isinstance(ticket, dict) else ticket.as_dict()
    return dict(data)
