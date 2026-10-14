# Copyright (c) 2026, rtCamp and contributors
# For license information, please see license.txt

"""HDX Macro: validation of a macro's actions and response, and who may see and change it.

A macro's scope is Global, Team (rows in `teams`) or Personal (its owner). Managers
(common.permissions.is_manager) see and manage every macro. Other agents read Global macros and Team
macros of a team they belong to, and create, edit and delete only their own Personal macros.
"""

from typing import Any

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import get_datetime, getdate, strip_html_tags
from frappe.utils.jinja import validate_template

from frappe_helpdesk_extended.common import names
from frappe_helpdesk_extended.common.permissions import is_agent, is_manager, user_teams

GLOBAL, TEAM, PERSONAL = "Global", "Team", "Personal"

# Fields on HD Ticket that must never be settable by an agent action —
# whether via a macro or a sidebar edit. These are system-managed (SLA engine,
# merge flow, portal, feedback flow, rules) and direct writes corrupt invariants.
# The frontend mirrors this in MacroView.vue's EXCLUDED_FIELDNAMES to keep the picker in sync.
SENSITIVE_MACRO_FIELDS = {
    # SLA configuration and timestamps — tampering masks SLA breaches
    # and corrupts reporting.
    "sla",
    "service_level_agreement_creation",
    "agreement_status",
    "response_by",
    "resolution_by",
    "first_responded_on",
    "resolution_date",
    "last_agent_response",
    "last_customer_response",
    "opening_date",
    "opening_time",
    "on_hold_since",
    "raised_outside_working_hours",
    # Computed SLA metrics — derived values; setting them directly
    # corrupts dashboards and reports.
    "total_hold_time",
    "first_response_time",
    "avg_response_time",
    "resolution_time",
    "user_resolution_time",
    # Customer feedback — must come from the customer via the
    # feedback flow, not from an agent action.
    "feedback_rating",
    "feedback",
    "feedback_extra",
    names.SATISFACTION_OFFERED,
    # Rule bookkeeping — written by the status hook and the trigger engine.
    names.STATUS_CHANGED_ON,
    names.SOLVED_ON,
    names.DIRECT_CLOSED_ON,
    names.CREATED_PASS_PENDING,
    # Assignment goes through the `_assignee` action (Helpdesk's assign_to), never the raw JSON.
    "_assign",
    # State-machine / system-managed — writing directly bypasses the
    # flows that normally manage this state (merge UI, portal submission,
    # split tracking, derived status category).
    "status_category",
    "is_merged",
    "merged_with",
    "via_customer_portal",
    "ticket_split_from",
    "template",
    "key",
}

# Field types that hold no runtime value and cannot be set on a ticket.
# Mirrors the frontend EXCLUDED_FIELDTYPES in MacroView.vue / MacroFormContent.vue.
EXCLUDED_FIELDTYPES = {
    "Section Break",
    "Column Break",
    "Tab Break",
    "Table",
    "Table MultiSelect",
    "HTML",
    "Button",
    "Heading",
    "Fold",
    "Geolocation",
}


class HDXMacro(Document):
    # begin: auto-generated types
    # This code is auto-generated. Do not modify anything in this block.

    from typing import TYPE_CHECKING

    if TYPE_CHECKING:
        from frappe.types import DF

        from frappe_helpdesk_extended.helpdesk_extended.doctype.hdx_macro_action.hdx_macro_action import (
            HDXMacroAction,
        )
        from frappe_helpdesk_extended.helpdesk_extended.doctype.hdx_macro_team.hdx_macro_team import HDXMacroTeam

        actions: DF.Table[HDXMacroAction]
        available_for: DF.Literal["Global", "Team", "Personal"]
        description: DF.SmallText | None
        enabled: DF.Check
        has_response: DF.Check
        response: DF.TextEditor | None
        response_type: DF.Literal["Communication", "Comment"]
        teams: DF.TableMultiSelect[HDXMacroTeam]
        title: DF.Data
    # end: auto-generated types

    @staticmethod
    def default_list_data() -> dict:
        columns = [
            {"label": "Title", "type": "Data", "key": "title", "width": "18rem"},
            {"label": "Description", "type": "Data", "key": "description", "width": "22rem"},
            {"label": "Scope", "type": "Data", "key": "available_for", "width": "10rem"},
        ]
        return {"columns": columns, "rows": ["name", "title", "description", "available_for", "owner"]}

    def validate(self) -> None:
        self._validate_teams()
        self._validate_scope_permission()
        self._validate_actions()
        self._validate_response()

    def _validate_scope_permission(self) -> None:
        """Only managers give a macro a shared scope (Global or Team) or change a shared macro's teams."""
        if is_manager() or self.available_for == PERSONAL:
            if not self.is_new() and self.available_for == PERSONAL and self.owner != frappe.session.user:
                # Personal is single-owner: whoever makes a macro Personal owns it from now on, or it would
                # be invisible to them. `owner` is set-only-once, so on_update writes it after the save.
                self.flags.hdx_new_macro_owner = frappe.session.user
            return

        before = None if self.is_new() else self.get_doc_before_save()
        if before and before.available_for == self.available_for and doc_teams(before) == doc_teams(self):
            return
        frappe.throw(
            _("Only Agent Managers can make a macro {0}.").format(_(self.available_for)),
            frappe.PermissionError,
        )

    def on_update(self) -> None:
        new_owner = self.flags.get("hdx_new_macro_owner")
        if new_owner:
            self.db_set("owner", new_owner, update_modified=False)

    def _validate_teams(self) -> None:
        if self.available_for == TEAM and not self.teams:
            frappe.throw(_("At least one team is required when scope is set to Team."))

    def _validate_actions(self) -> None:
        if not self.has_response and not self.actions:
            frappe.throw(_("A macro must have at least one action or a response."))

        from frappe_helpdesk_extended.rules.macros import SPECIAL_MACRO_FIELDS, _registered_field

        ticket_meta = frappe.get_meta("HD Ticket")
        seen_fields = set()
        for action in self.actions:
            action.field = (action.field or "").strip().lower()

            if action.field in seen_fields:
                frappe.throw(
                    _("Duplicate action for field {0}. Each field can only be targeted once.").format(
                        frappe.bold(action.field)
                    )
                )
            seen_fields.add(action.field)

            if action.field in SPECIAL_MACRO_FIELDS:
                self._validate_special_action(action)
                continue

            entry, registered_field = _registered_field(action.field)
            if entry:
                if not registered_field or registered_field in (entry.get("read_only") or ()):
                    frappe.throw(_("{0} cannot be modified via macros.").format(frappe.bold(action.field)))
                if entry.get("validate"):
                    frappe.get_attr(entry["validate"])(registered_field, action.value)
                continue

            if action.field in SENSITIVE_MACRO_FIELDS:
                frappe.throw(_("{0} cannot be modified via macros.").format(frappe.bold(action.field)))

            # Macro-only rule: SENSITIVE_MACRO_FIELDS is shared with the sidebar
            # validator, which must keep accepting the first customer write.
            if action.field == "customer":
                frappe.throw(_("The ticket customer cannot be set via macros."))

            if not ticket_meta.has_field(action.field):
                frappe.throw(_("Field {0} does not exist on HD Ticket.").format(frappe.bold(action.field)))

            df = ticket_meta.get_field(action.field)
            label = frappe.bold(df.label or action.field)
            if df.fieldtype in EXCLUDED_FIELDTYPES:
                frappe.throw(_("{0} ({1}) cannot be used in macros.").format(label, df.fieldtype))
            if df.fieldtype == "Select" and df.options:
                valid_options = [o for o in df.options.split("\n") if o]
                if action.value and action.value not in valid_options:
                    frappe.throw(
                        _("{0} is not a valid option for {1}. Valid options: {2}").format(
                            frappe.bold(action.value), label, ", ".join(valid_options)
                        )
                    )
            elif df.fieldtype == "Check" and action.value not in (None, "", 0, 1, "0", "1"):
                frappe.throw(_("{0} only accepts Yes/No values.").format(label))
            elif df.fieldtype == "Date" and action.value:
                try:
                    getdate(action.value)
                except Exception:
                    frappe.throw(_("{0} must be a valid date.").format(label))
            elif df.fieldtype == "Datetime" and action.value:
                try:
                    get_datetime(action.value)
                except Exception:
                    frappe.throw(_("{0} must be a valid date and time.").format(label))
            elif df.fieldtype in {"Int", "Float", "Currency", "Percent"} and action.value not in (None, ""):
                try:
                    float(str(action.value))
                except TypeError, ValueError:
                    frappe.throw(_("{0} must be a valid number.").format(label))
            elif df.fieldtype == "Link" and action.value:
                if not frappe.db.exists(df.options, action.value):
                    frappe.throw(_("{0} must reference an existing {1} record.").format(label, frappe.bold(df.options)))

    def _validate_special_action(self, action: Document) -> None:
        from frappe_helpdesk_extended.rules.macros import ME_SENTINEL, SPECIAL_FIELD_LABELS, split_user_values

        label = SPECIAL_FIELD_LABELS.get(action.field, action.field)

        if action.field in ("_add_tags", "_remove_tags", "_set_tags"):
            if not action.value or not action.value.strip():
                frappe.throw(_("{0} requires at least one tag.").format(frappe.bold(label)))

        elif action.field == "_assignee":
            # `@me` is whoever applies the macro, so it is not checked against the author here.
            tokens = split_user_values(action.value)
            if not tokens:
                frappe.throw(_("{0} requires at least one user.").format(frappe.bold(label)))
            missing = [user for user in tokens if user != ME_SENTINEL and not frappe.db.exists("User", user)]
            if missing:
                frappe.throw(
                    _("{0}: user {1} does not exist.").format(frappe.bold(label), frappe.bold(", ".join(missing)))
                )

        elif action.field == "_add_follower":
            if not action.value or not action.value.strip():
                frappe.throw(_("{0} requires a user.").format(frappe.bold(label)))
            if not frappe.db.exists("User", action.value.strip()):
                frappe.throw(_("{0}: user {1} does not exist.").format(frappe.bold(label), frappe.bold(action.value)))

    def _validate_response(self) -> None:
        if self.has_response:
            # Strip HTML tags and whitespace to check if there's actual content
            if not strip_html_tags(self.response or "").strip():
                frappe.throw(_("Response cannot be empty"))
            validate_template(self.response)


def doc_teams(doc: Document) -> set[str]:
    return {row.team for row in doc.get("teams") or [] if row.team}


def _persisted_scope_and_teams(doc: Document) -> tuple[str, set[str], str]:
    """Scope, teams and owner as stored: has_permission runs on the submitted doc, which for an update
    already carries the edit, and a scope change is authorized by validate, not here."""
    if doc.is_new():
        return doc.available_for, doc_teams(doc), doc.owner
    row = frappe.db.get_value(names.MACRO, doc.name, ["available_for", "owner"], as_dict=True)
    if not row:
        return doc.available_for, doc_teams(doc), doc.owner
    teams = set()
    if row.available_for == TEAM:
        teams = set(frappe.get_all(names.MACRO_TEAM, filters={"parent": doc.name}, pluck="team"))
    return row.available_for, teams, row.owner


def has_permission(doc: Document, ptype: str | None = None, user: str | None = None, **kwargs: Any) -> bool:
    user = user or frappe.session.user
    if is_manager(user):
        return True
    if not is_agent(user):
        return False

    scope, teams, owner = _persisted_scope_and_teams(doc)
    if scope == PERSONAL:
        return ptype == "create" or owner == user
    if ptype == "create":
        # A shared scope on a new macro is refused by validate with a clear message.
        return True
    if ptype == "read":
        return scope == GLOBAL or bool(teams & user_teams(user))
    return False


def permission_query(user: str | None = None, doctype: str | None = None) -> str:
    user = user or frappe.session.user
    if is_manager(user):
        return ""
    if not is_agent(user):
        return "1=0"

    table = f"`tab{names.MACRO}`"
    user_escaped = frappe.db.escape(user)
    return (
        f"({table}.available_for = '{GLOBAL}'"
        f" or ({table}.available_for = '{PERSONAL}' and {table}.owner = {user_escaped})"
        f" or ({table}.available_for = '{TEAM}' and exists ("
        f"select 1 from `tab{names.MACRO_TEAM}` mt"
        " join `tabHD Team Member` tm on tm.parent = mt.team"
        " join `tabHD Team` t on t.name = mt.team and t.disabled = 0"
        f" where mt.parent = {table}.name and tm.user = {user_escaped})))"
    )
