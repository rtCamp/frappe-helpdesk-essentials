"""Safe Jinja context helpers.

Provides allowlisted User/Contact field access for any feature that exposes
doc data in outgoing Jinja templates (macros, triggers, automations).

Usage:
    from frappe_helpdesk_extended.rules.jinja import safe_user_dict, safe_fields
    from frappe_helpdesk_extended.rules.jinja import restricted_render_template

    ctx = safe_user_dict("user@example.com")
    rendered = restricted_render_template("Hello {{ requester.first_name }}", ctx)
"""

from typing import Any, Self

import frappe
from frappe.model.document import Document
from frappe.utils.jinja import _get_jenv
from jinja2 import ChainableUndefined, Environment


class _SilentUndefined(ChainableUndefined):
    """Undefined that also swallows function calls.

    ``ChainableUndefined`` handles ``{{ frappe.foo.bar }}`` (attribute chains)
    but still raises when the template tries to *call* the undefined value,
    e.g. ``{{ frappe.get_doc("User", "x") }}``.  This subclass makes calls
    return another ``_SilentUndefined`` so the whole expression silently
    resolves to an empty string."""

    def __call__(self, *args: Any, **kwargs: Any) -> Self:
        return self


# Fields safe to expose in outgoing Jinja templates.
# Common across User and Contact doctypes. Fields that don't exist
# on a given doctype are naturally skipped by safe_fields().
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
    """Return field names from ``doctype`` that are in the allowlist."""
    meta = frappe.get_meta(doctype)
    return [f.fieldname for f in meta.fields if f.fieldname in ALLOWED_FIELDS]


def _get_restricted_jenv() -> Environment:
    """Return a sandboxed Jinja env for user-authored templates.

    Uses Frappe's ``_get_jenv()`` as the base so we inherit its
    ``FrappeSandboxedEnvironment``, ``UNSAFE_ATTRIBUTES`` blocklist, and
    built-in filters — but does NOT add:

    - ``get_safe_globals()`` — exposes ``frappe.get_doc``, ``frappe.call``,
      ``frappe.sendmail``, ``frappe.qb``, etc.
    - ``get_jinja_hooks()`` — the hook methods (``inspect``, ``web_blocks``,
      ``include_script``, etc.) import frappe internally and can escape the
      sandbox.  The hook filters (``global_date_format``, ``markdown``,
      ``abs_url``) are website-oriented and not needed here."""

    if jenv := getattr(frappe.local, "hdx_restricted_jenv", None):
        return jenv

    base = _get_jenv()
    jenv = base.overlay()

    # _SilentUndefined so {{ frappe.anything() }} silently renders as ""
    # instead of raising UndefinedError.  The base env uses DebugUndefined
    # which is useful for system templates but too strict for user-authored
    # content that may reference variables we intentionally stripped.
    jenv.undefined = _SilentUndefined

    frappe.local.hdx_restricted_jenv = jenv
    return jenv


def restricted_render_template(template_string: str, context: dict) -> str:
    """Render a user-authored template in a restricted Jinja environment.

    The restricted env has jinja hook filters/methods available but does NOT
    expose ``frappe.get_doc``, ``frappe.call``, ``frappe.sendmail``, etc.
    Use this for any template whose source is user/admin-authored content
    (macros, triggers, automations) — NOT for system templates."""
    if not template_string or ("{" not in template_string and "%" not in template_string):
        return template_string or ""

    jenv = _get_restricted_jenv()
    compiled = jenv.from_string(template_string)
    return compiled.render(context)


def safe_user_dict(user_name: str | None) -> dict:
    """Return a User doc filtered to only allowlisted fields.

    Reusable across macros, triggers, and anywhere else a User doc is
    exposed in Jinja templates."""
    if not user_name:
        return {}
    doc = frappe.get_cached_doc("User", user_name)
    allowed = safe_fields("User")
    ctx = {k: doc.get(k) for k in allowed if doc.get(k) is not None}
    # name is the primary key (== email for User), always safe to include
    ctx["name"] = doc.name
    return ctx


def safe_ticket_dict(ticket: Document | dict) -> dict:
    """Return an HD Ticket as a dict for use in Jinja template contexts.

    All ticket fields are exposed for read access in templates (e.g.
    ``{{ ticket.response_by }}``, ``{{ ticket.resolution_by }}``).
    Write protection is enforced separately — ``SENSITIVE_MACRO_FIELDS``
    in ``hdx_macro.py`` and the macro action picker in the frontend
    still block agents from *setting* those fields via macros or triggers."""
    data = ticket if isinstance(ticket, dict) else ticket.as_dict()
    return dict(data)
