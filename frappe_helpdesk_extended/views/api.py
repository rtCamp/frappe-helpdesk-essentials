"""Views the ticket list offers each user, the settings list of all views, and per-view ticket counts."""

import json

import frappe
from frappe import _
from frappe.model import OPTIONAL_FIELDS, default_fields
from frappe.query_builder import DocType
from helpdesk.api.doc import handle_assigned_on_filter, handle_at_me_support

from frappe_helpdesk_extended.common import names
from frappe_helpdesk_extended.common.permissions import is_manager, team_member_subquery
from frappe_helpdesk_extended.common.registry import resolve_view_filters, view_filter_resolvers

COUNT_CAP = 10000
MAX_VIEWS = 50


def _is_true(value: bool | str | int | None) -> bool:
    if isinstance(value, str):
        return value.lower() in ("1", "true")
    return bool(value)


@frappe.whitelist(methods=["GET"])
@frappe.read_only()
def get_user_views(dt: str | None = None, is_customer_portal: bool | str | int = False) -> list[dict]:
    """The enabled views the session user may pick in the list, default views first, then newest.

    Managers get every enabled view; agents get public ones, their own, and team views of their teams.
    """
    if not dt or is_customer_portal is False:
        raw_filters = frappe.parse_json(frappe.form_dict.get("filters") or {}) or {}
        dt = dt or raw_filters.get("dt")
        if is_customer_portal is False and "is_customer_portal" in raw_filters:
            is_customer_portal = raw_filters.get("is_customer_portal")
    is_customer_portal = _is_true(is_customer_portal)

    user = frappe.session.user
    HDView = DocType("HD View")
    disabled = HDView[names.VIEW_DISABLED]
    team_restricted = HDView[names.VIEW_TEAM_RESTRICTED]

    query = (
        frappe.qb.from_(HDView)
        .select(HDView.star)
        .where(HDView.is_customer_portal == int(is_customer_portal))
        .where((disabled == 0) | disabled.isnull())
        .orderby(HDView.is_default, order=frappe.qb.desc)
        .orderby(HDView.modified, order=frappe.qb.desc)
    )
    if dt:
        query = query.where(HDView.dt == dt)

    if is_customer_portal or not is_manager(user):
        ViewTeam = DocType(names.VIEW_TEAM)
        views_of_my_teams = (
            frappe.qb.from_(ViewTeam)
            .select(ViewTeam.parent)
            .where(ViewTeam.parentfield == names.VIEW_TEAMS)
            .where(ViewTeam.team.isin(team_member_subquery(user)))
        )
        query = query.where(
            (((HDView.public == 1) | (HDView.user == user)) & (team_restricted == 0))
            | ((team_restricted == 1) & HDView.name.isin(views_of_my_teams))
        )

    views = query.run(as_dict=True)
    _attach_team_rows(views)
    return views


def _attach_team_rows(views: list[dict]) -> None:
    """Add each view's teams as `hdx_teams: [{"team": ...}]`, the shape frappe.client.get returns."""
    for view in views:
        view[names.VIEW_TEAMS] = []
    restricted = [view["name"] for view in views if view.get(names.VIEW_TEAM_RESTRICTED)]
    if not restricted:
        return

    ViewTeam = DocType(names.VIEW_TEAM)
    rows = (
        frappe.qb.from_(ViewTeam)
        .select(ViewTeam.parent, ViewTeam.team)
        .where(ViewTeam.parentfield == names.VIEW_TEAMS)
        .where(ViewTeam.parent.isin(restricted))
        .orderby(ViewTeam.idx)
        .run(as_dict=True)
    )
    by_parent: dict[str, list[dict]] = {}
    for row in rows:
        by_parent.setdefault(row.parent, []).append({"team": row.team})
    for view in views:
        view[names.VIEW_TEAMS] = by_parent.get(view["name"], [])


@frappe.whitelist(methods=["GET"])
@frappe.read_only()
def get_all_views(dt: str | None = None) -> list[dict]:
    """Every agent view with its teams, disabled ones included, for the settings page. Managers only."""
    if not is_manager():
        frappe.throw(_("Only Agent Managers can manage views."), frappe.PermissionError)

    HDView = DocType("HD View")
    query = (
        frappe.qb.from_(HDView)
        .select(
            HDView.name,
            HDView.label,
            HDView.icon,
            HDView.public,
            HDView.pinned,
            HDView.is_default,
            HDView.is_standard,
            HDView[names.VIEW_TEAM_RESTRICTED],
            HDView[names.VIEW_DISABLED],
            HDView.user,
            HDView.dt,
            HDView.is_customer_portal,
        )
        .where(HDView.is_customer_portal == 0)
        .orderby(HDView.is_default, order=frappe.qb.desc)
        .orderby(HDView.label, order=frappe.qb.asc)
    )
    if dt:
        query = query.where(HDView.dt == dt)
    views = query.run(as_dict=True)
    _attach_team_rows(views)
    return views


def _parse_filters(raw: str | dict | list | None) -> dict | list:
    """A stored `HD View.filters` value as a dict or condition list, with `@me` resolved."""
    if not raw:
        return {}
    if isinstance(raw, str):
        try:
            raw = json.loads(raw)
        except json.JSONDecodeError, TypeError:
            return {}
    if isinstance(raw, dict | list):
        return handle_at_me_support(raw)
    return {}


def _build_all_counts(view_filters_map: dict) -> dict:
    """Counts for the unfiltered list ("__all__") and each visible view; a count that cannot be
    computed is left out, since an unfiltered number in its place would overstate the view."""
    counts = {}
    all_filters = _parse_filters(view_filters_map["__all__"]) if "__all__" in view_filters_map else None
    all_count = _safe_count(all_filters)
    if all_count is not None:
        counts["__all__"] = all_count

    for view in get_user_views(dt="HD Ticket", is_customer_portal=0)[:MAX_VIEWS]:
        raw = view_filters_map.get(view["name"], view.get("filters"))
        count = _safe_count(_parse_filters(raw))
        if count is not None:
            counts[view["name"]] = count
    return counts


@frappe.whitelist(methods=["GET"])
@frappe.read_only()
def get_view_counts(view: str | None = None, view_filters: str | None = None) -> dict[str, int]:
    """{view name: ticket count} for the views visible to the session user, capped at COUNT_CAP.

    `view_filters` (JSON) maps view names, or "__all__", to filters that replace the stored ones, so the
    counts can follow what the user has filtered in the list. With `view`, only that view is counted.
    """
    try:
        overrides = frappe.parse_json(view_filters) if view_filters else {}
    except Exception:
        overrides = {}
    if not isinstance(overrides, dict):
        overrides = {}

    if not view:
        return _build_all_counts(overrides)

    if view == "__all__":
        count = _safe_count(_parse_filters(overrides["__all__"]) if "__all__" in overrides else None)
        return {} if count is None else {"__all__": count}

    visible = {v["name"]: v for v in get_user_views(dt="HD Ticket", is_customer_portal=0)}
    if view not in visible:
        return {}
    count = _safe_count(_parse_filters(overrides.get(view, visible[view].get("filters"))))
    return {} if count is None else {view: count}


class UnsupportedFilters(Exception):
    """A filter set that cannot be applied in full."""


def _filter_field_names(filters: dict | list | tuple | None) -> list[str] | None:
    """Field names a filter set queries, or None if its shape is unusable."""
    if isinstance(filters, dict):
        return [str(key) for key in filters]
    if not isinstance(filters, list | tuple):
        return None

    field_names = []
    for condition in filters:
        if not isinstance(condition, list | tuple):
            return None
        if len(condition) == 4:
            field_names.append(str(condition[1]))
        elif len(condition) == 3:
            field_names.append(str(condition[0]))
        else:
            return None
    return field_names


def _assert_filters_applicable(filters: dict | list) -> None:
    """Reject a filter set naming anything that is not an HD Ticket field or a registered view key.

    A positional key such as "0" from a malformed payload lands here, as does any pseudo-field left
    after the translations in _prepare_filters.
    """
    field_names = _filter_field_names(filters)
    if field_names is None:
        raise UnsupportedFilters("unusable filter shape")

    meta = frappe.get_meta("HD Ticket")
    registered = view_filter_resolvers("HD Ticket")
    unknown = [
        name
        for name in field_names
        if name not in OPTIONAL_FIELDS
        and name not in default_fields
        and name not in registered
        and not meta.get_field(name)
    ]
    if unknown:
        raise UnsupportedFilters(f"unknown filter fields: {', '.join(sorted(unknown))}")


def _prepare_filters(filters: dict | list) -> dict | list | None:
    """The translations the ticket list applies: `__assigned_on` through ToDo, then registered view keys."""
    handle_assigned_on_filter(filters, "HD Ticket")
    _assert_filters_applicable(filters)
    return resolve_view_filters("HD Ticket", filters)


def _capped_count(filters: dict | list | None = None) -> int:
    """HD Tickets matching `filters`, up to COUNT_CAP. Raises rather than count wider than the filters."""
    filters = _prepare_filters(filters) if filters else {}
    try:
        rows = frappe.get_list(
            "HD Ticket", filters=filters, fields=["name"], limit=COUNT_CAP, as_list=True, ignore_ifnull=True
        )
    except frappe.PermissionError as e:
        raise UnsupportedFilters(str(e)) from e
    return len(rows)


def _safe_count(filters: dict | list | None = None) -> int | None:
    try:
        return _capped_count(filters)
    except UnsupportedFilters as e:
        frappe.logger("frappe_helpdesk_extended").warning(f"view count skipped: {e}")
        return None
