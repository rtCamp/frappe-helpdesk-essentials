"""Install and uninstall: the fields the app adds to Helpdesk's doctypes, and indexes."""

import frappe
from frappe.custom.doctype.custom_field.custom_field import create_custom_fields

from frappe_helpdesk_extended.common import names

MODULE = "Helpdesk Extended"


def _field(fieldname: str, fieldtype: str, label: str, **extra: str | int) -> dict[str, str | int]:
    return {"fieldname": fieldname, "fieldtype": fieldtype, "label": label, "module": MODULE, **extra}


_TIMESTAMP = {"read_only": 1, "no_copy": 1, "search_index": 1}

CUSTOM_FIELDS = {
    "HD Ticket": [
        _field("hdx_tab", "Tab Break", "Extended", insert_after="feedback_extra"),
        _field(names.STATUS_CHANGED_ON, "Datetime", "Status Changed On", insert_after="hdx_tab", **_TIMESTAMP),
        _field(names.SOLVED_ON, "Datetime", "Solved On", insert_after=names.STATUS_CHANGED_ON, **_TIMESTAMP),
        _field(
            names.DIRECT_CLOSED_ON,
            "Datetime",
            "Closed Without Solving On",
            insert_after=names.SOLVED_ON,
            **_TIMESTAMP,
        ),
        _field("hdx_column_break", "Column Break", "", insert_after=names.DIRECT_CLOSED_ON),
        _field(
            names.SATISFACTION_OFFERED,
            "Check",
            "Satisfaction Offered",
            insert_after="hdx_column_break",
            read_only=1,
            no_copy=1,
        ),
        _field(
            names.CREATED_PASS_PENDING,
            "Check",
            "Created Triggers Pending",
            insert_after=names.SATISFACTION_OFFERED,
            read_only=1,
            hidden=1,
            no_copy=1,
        ),
    ],
    "HD View": [
        _field(names.VIEW_TEAM_RESTRICTED, "Check", "Team Restricted", insert_after="public"),
        _field(
            names.VIEW_TEAMS,
            "Table",
            "Teams",
            options=names.VIEW_TEAM,
            insert_after=names.VIEW_TEAM_RESTRICTED,
            depends_on=f"eval:doc.{names.VIEW_TEAM_RESTRICTED}",
        ),
        _field(names.VIEW_DISABLED, "Check", "Disabled", insert_after="is_customer_portal"),
    ],
}

# Indexes on Helpdesk and Frappe tables: (doctype, index name, columns). Single-column indexes on the
# app's own fields come from `search_index` above and in the doctype JSON.
INDEXES = (
    # Hourly automations: "hours since status X" is status equality plus a range on the change time.
    ("HD Ticket", "hdx_status_status_changed_on", ("status", names.STATUS_CHANGED_ON)),
    ("HD Ticket", "hdx_status_modified", ("status", "modified")),
    # Assignee conditions in hourly automations go through ToDo; `_assign LIKE` cannot use an index.
    ("ToDo", "hdx_reference_type_allocated_to_status", ("reference_type", "allocated_to", "status")),
    # Rules look up the requester's user by email when rendering messages and checking requester conditions.
    ("User", "hdx_email", ("email",)),
    # Personal and team-restricted views.
    ("HD View", "hdx_user", ("user",)),
    ("HD Team Member", "hdx_user", ("user",)),
)


def after_install() -> None:
    setup()


def before_uninstall() -> None:
    teardown()


def setup() -> None:
    create_custom_fields(CUSTOM_FIELDS, update=True)
    for doctype, index_name, columns in INDEXES:
        frappe.db.add_index(doctype, list(columns), index_name)


def teardown() -> None:
    """Put Helpdesk's tables back as they were: drop the app's indexes, fields and columns."""
    for doctype, index_name, _columns in INDEXES:
        _drop_index(doctype, index_name)
    for doctype, fields in CUSTOM_FIELDS.items():
        columns = set(frappe.db.get_table_columns(doctype))
        for field in fields:
            name = frappe.db.get_value("Custom Field", {"dt": doctype, "fieldname": field["fieldname"]})
            if name:
                # Uninstall runs as the bench user; the app removes only the fields it created.
                frappe.delete_doc("Custom Field", name, ignore_permissions=True, force=True)
            if field["fieldname"] in columns:
                frappe.db.sql_ddl(f"ALTER TABLE `tab{doctype}` DROP COLUMN `{field['fieldname']}`")
        frappe.clear_cache(doctype=doctype)


def _drop_index(doctype: str, index_name: str) -> None:
    if frappe.db.has_index(f"tab{doctype}", index_name):
        frappe.db.sql_ddl(f"ALTER TABLE `tab{doctype}` DROP INDEX `{index_name}`")
