"""Install and uninstall: the fields, permission rows and indexes the app adds to Helpdesk's and Frappe's doctypes."""

import frappe
from frappe.custom.doctype.custom_field.custom_field import create_custom_fields

from frappe_helpdesk_essentials.common import names

MODULE = "Helpdesk Essentials"


def _field(fieldname: str, fieldtype: str, label: str, **extra: str | int) -> dict[str, str | int]:
    return {"fieldname": fieldname, "fieldtype": fieldtype, "label": label, "module": MODULE, **extra}


_TIMESTAMP = {"read_only": 1, "no_copy": 1, "search_index": 1}

# AI triage results sit at permission level 1 (see setup_triage_permissions).
_TRIAGE = {"permlevel": 1, "no_copy": 1}
_TRIAGE_CONFIDENCE = {**_TRIAGE, "read_only": 1, "precision": "4", "description": "0.0 to 1.0"}
TRIAGE_FIELDS = [
    _field("hdx_ai_triage_section", "Section Break", "AI Triage", insert_after=names.CREATED_PASS_PENDING),
    _field(
        names.TRIAGE_STATUS,
        "Select",
        "Triage Status",
        options="\nPending\nCompleted\nFailed",
        insert_after="hdx_ai_triage_section",
        read_only=1,
        search_index=1,
        **_TRIAGE,
    ),
    _field(
        names.TRIAGE_INTENT_FIELD,
        "Link",
        "AI Intent",
        options=names.TRIAGE_INTENT,
        insert_after=names.TRIAGE_STATUS,
        search_index=1,
        **_TRIAGE,
    ),
    _field(
        names.TRIAGE_SUB_INTENT_FIELD,
        "Link",
        "AI Sub-Intent",
        options=names.TRIAGE_SUB_INTENT,
        insert_after=names.TRIAGE_INTENT_FIELD,
        **_TRIAGE,
    ),
    _field(
        names.TRIAGE_SENTIMENT_FIELD,
        "Link",
        "AI Sentiment",
        options=names.TRIAGE_SENTIMENT,
        insert_after=names.TRIAGE_SUB_INTENT_FIELD,
        search_index=1,
        **_TRIAGE,
    ),
    _field("hdx_ai_triage_column", "Column Break", "", insert_after=names.TRIAGE_SENTIMENT_FIELD),
    _field(names.TRIAGE_LANGUAGE, "Data", "AI Language", insert_after="hdx_ai_triage_column", **_TRIAGE),
    _field(
        names.TRIAGE_PRIORITY,
        "Select",
        "AI Priority",
        options="\nlow\nnormal\nhigh\nurgent",
        insert_after=names.TRIAGE_LANGUAGE,
        **_TRIAGE,
    ),
    _field(names.TRIAGE_SUMMARY, "Small Text", "AI Summary", insert_after=names.TRIAGE_PRIORITY, **_TRIAGE),
    _field(
        names.TRIAGE_INTENT_CONFIDENCE,
        "Float",
        "AI Intent Confidence",
        insert_after=names.TRIAGE_SUMMARY,
        **_TRIAGE_CONFIDENCE,
    ),
    _field(
        names.TRIAGE_SENTIMENT_CONFIDENCE,
        "Float",
        "AI Sentiment Confidence",
        insert_after=names.TRIAGE_INTENT_CONFIDENCE,
        **_TRIAGE_CONFIDENCE,
    ),
    _field(
        names.TRIAGE_LANGUAGE_CONFIDENCE,
        "Float",
        "AI Language Confidence",
        insert_after=names.TRIAGE_SENTIMENT_CONFIDENCE,
        **_TRIAGE_CONFIDENCE,
    ),
]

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
        *TRIAGE_FIELDS,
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
    # Private and team views.
    ("HD View", "hdx_user", ("user",)),
    ("HD Team Member", "hdx_user", ("user",)),
)


def after_install() -> None:
    setup()


def before_uninstall() -> None:
    teardown()


def setup() -> None:
    create_custom_fields(CUSTOM_FIELDS, update=True)
    setup_triage_permissions()
    backfill_status_timestamps()
    for doctype, index_name, columns in INDEXES:
        frappe.db.add_index(doctype, list(columns), index_name)


def teardown() -> None:
    """Drop the app's permission rows, indexes, custom fields and columns from Helpdesk's and Frappe's tables."""
    teardown_triage_permissions()
    for doctype, index_name, _columns in INDEXES:
        _drop_index(doctype, index_name)
    for doctype, fields in CUSTOM_FIELDS.items():
        columns = set(frappe.db.get_table_columns(doctype))
        for field in fields:
            custom_field = frappe.db.get_value("Custom Field", {"dt": doctype, "fieldname": field["fieldname"]})
            if custom_field:
                # Uninstall runs as the bench user; the app removes only the fields it created.
                frappe.delete_doc("Custom Field", custom_field, ignore_permissions=True, force=True)
            if field["fieldname"] in columns:
                frappe.db.sql_ddl(f"ALTER TABLE `tab{doctype}` DROP COLUMN `{field['fieldname']}`")
        frappe.clear_cache(doctype=doctype)


def _drop_index(doctype: str, index_name: str) -> None:
    if frappe.db.has_index(f"tab{doctype}", index_name):
        frappe.db.sql_ddl(f"ALTER TABLE `tab{doctype}` DROP INDEX `{index_name}`")


# Customers read and write their own tickets, so the AI triage fields sit at permission level 1, which only these
# roles get. Helpdesk already keeps HD Ticket's permissions as Custom DocPerm rows; the app adds and removes only
# its own level-1 rows there, and add_permission creates the custom copy on a site that has none.

TRIAGE_PERMLEVEL = 1
TRIAGE_ROLES = ("System Manager", "Agent Manager", "Agent")
TICKET = "HD Ticket"


def backfill_status_timestamps() -> None:
    """Give tickets that predate the app the status timestamps it keeps from then on.

    Without them, "hours since <status>" automations never select a ticket that was already open at install.
    The status changed at the latest when the ticket was last modified, and a solved ticket was solved then.
    Only empty values are filled, so running this again (each migrate does) changes nothing.
    """
    ticket = frappe.qb.DocType("HD Ticket")
    frappe.qb.update(ticket).set(getattr(ticket, names.STATUS_CHANGED_ON), ticket.modified).where(
        getattr(ticket, names.STATUS_CHANGED_ON).isnull()
    ).run()
    frappe.qb.update(ticket).set(getattr(ticket, names.SOLVED_ON), ticket.modified).where(
        getattr(ticket, names.SOLVED_ON).isnull() & (ticket.status_category == "Resolved")
    ).run()


def setup_triage_permissions() -> None:
    from frappe.permissions import add_permission, update_permission_property

    for role in TRIAGE_ROLES:
        if not frappe.db.exists(
            "Custom DocPerm", {"parent": TICKET, "role": role, "permlevel": TRIAGE_PERMLEVEL, "if_owner": 0}
        ):
            add_permission(TICKET, role, TRIAGE_PERMLEVEL)
        update_permission_property(TICKET, role, TRIAGE_PERMLEVEL, "write", 1, validate=False)
    frappe.clear_cache(doctype=TICKET)


def teardown_triage_permissions() -> None:
    for docperm in frappe.get_all(
        "Custom DocPerm",
        {"parent": TICKET, "permlevel": TRIAGE_PERMLEVEL, "role": ["in", TRIAGE_ROLES]},
        pluck="name",
    ):
        # Uninstall runs as the bench user; only the app's own level-1 rows are removed.
        frappe.delete_doc("Custom DocPerm", docperm, ignore_permissions=True, force=True)
    frappe.clear_cache(doctype=TICKET)
