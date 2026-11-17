"""The data model is a contract with API clients: names, types and links must not drift."""

import frappe
from frappe.tests import IntegrationTestCase

from frappe_helpdesk_essentials.common import names
from frappe_helpdesk_essentials.install import INDEXES

ACTION_FIELDS = {
    "category": ("Data", None, 1, 0),
    "sub_category": ("Data", None, 0, 0),
    "value": ("Small Text", None, 0, 0),
    "subject": ("Small Text", None, 0, 0),
    "message": ("Text Editor", None, 0, 0),
}
INTENT_FIELDS = {
    "title": ("Data", None, 1, 1),
    "description": ("Small Text", None, 0, 0),
    "enabled": ("Check", None, 0, 0),
}

# Maps each doctype to {fieldname: (fieldtype, options, reqd, unique)}. Options of None are not checked.
MODEL = {
    names.TRIGGER_CATEGORY: {
        "category_name": ("Data", None, 1, 1),
        "category_order": ("Int", None, 0, 0),
    },
    names.TRIGGER: {
        "trigger_name": ("Data", None, 1, 0),
        "description": ("Small Text", None, 0, 0),
        "trigger_category": ("Link", names.TRIGGER_CATEGORY, 1, 0),
        "trigger_order": ("Int", None, 0, 0),
        "meet_all": ("JSON", None, 0, 0),
        "meet_any": ("JSON", None, 0, 0),
        "actions": ("Table", names.TRIGGER_ACTION, 0, 0),
        "disabled": ("Check", None, 0, 0),
    },
    names.TRIGGER_ACTION: ACTION_FIELDS,
    names.AUTOMATION: {
        "automation_name": ("Data", None, 1, 0),
        "meet_all": ("JSON", None, 0, 0),
        "meet_any": ("JSON", None, 0, 0),
        "actions": ("Table", names.AUTOMATION_ACTION, 0, 0),
        "disabled": ("Check", None, 0, 0),
    },
    names.AUTOMATION_ACTION: ACTION_FIELDS,
    names.MACRO: {
        "title": ("Data", None, 1, 0),
        "description": ("Small Text", None, 0, 0),
        "available_for": ("Select", "Global\nTeam\nPersonal", 1, 0),
        "teams": ("Table MultiSelect", names.MACRO_TEAM, 0, 0),
        "actions": ("Table", names.MACRO_ACTION, 0, 0),
        "has_response": ("Check", None, 0, 0),
        "response_type": ("Select", "Communication\nComment", 0, 0),
        "response": ("Text Editor", None, 0, 0),
        "enabled": ("Check", None, 0, 0),
    },
    names.MACRO_ACTION: {"field": ("Data", None, 1, 0), "value": ("Small Text", None, 0, 0)},
    names.MACRO_TEAM: {"team": ("Link", "HD Team", 1, 0)},
    names.VIEW_TEAM: {"team": ("Link", "HD Team", 1, 0)},
    names.TRIAGE_LOG: {
        "ticket": ("Link", "HD Ticket", 1, 0),
        "status": ("Select", "Pending\nCompleted\nFailed", 1, 0),
        "intent": ("Link", names.TRIAGE_INTENT, 0, 0),
        "sub_intent": ("Link", names.TRIAGE_SUB_INTENT, 0, 0),
        "sentiment": ("Link", names.TRIAGE_SENTIMENT, 0, 0),
        "language": ("Data", None, 0, 0),
        "priority": ("Data", None, 0, 0),
        "summary": ("Small Text", None, 0, 0),
        "confidence_intent": ("Float", None, 0, 0),
        "confidence_sentiment": ("Float", None, 0, 0),
        "confidence_language": ("Float", None, 0, 0),
        "model": ("Data", None, 0, 0),
        "triaged_at": ("Datetime", None, 0, 0),
        "tokens_in": ("Int", None, 0, 0),
        "tokens_out": ("Int", None, 0, 0),
        "raw_response": ("JSON", None, 0, 0),
        "error": ("Small Text", None, 0, 0),
    },
    names.TRIAGE_INTENT: INTENT_FIELDS,
    names.TRIAGE_SUB_INTENT: INTENT_FIELDS,
    names.TRIAGE_SENTIMENT: {"icon": ("Data", None, 0, 0)},
    names.SETTINGS: {
        "automations_enabled": ("Check", None, 0, 0),
        "ai_enabled": ("Check", None, 0, 0),
        "auto_triage_on_create": ("Check", None, 0, 0),
        "require_triage_before_triggers": ("Check", None, 0, 0),
        "lock_timeout_minutes": ("Int", None, 0, 0),
        "provider": ("Select", "OpenAI-compatible\nAzure OpenAI", 0, 0),
        "endpoint": ("Data", None, 0, 0),
        "api_key": ("Password", None, 0, 0),
        "model": ("Data", None, 0, 0),
        "api_version": ("Data", None, 0, 0),
        "request_timeout": ("Int", None, 0, 0),
        "extra_headers": ("Small Text", None, 0, 0),
        "prompt_template": ("Code", None, 0, 0),
        "block_macros_while_pending": ("Check", None, 0, 0),
    },
    # Fields the app adds to Helpdesk's doctypes.
    "HD Ticket": {
        names.STATUS_CHANGED_ON: ("Datetime", None, 0, 0),
        names.SOLVED_ON: ("Datetime", None, 0, 0),
        names.DIRECT_CLOSED_ON: ("Datetime", None, 0, 0),
        names.SATISFACTION_OFFERED: ("Check", None, 0, 0),
        names.CREATED_PASS_PENDING: ("Check", None, 0, 0),
        names.TRIAGE_STATUS: ("Select", "\nPending\nCompleted\nFailed", 0, 0),
        names.TRIAGE_INTENT_FIELD: ("Link", names.TRIAGE_INTENT, 0, 0),
        names.TRIAGE_SUB_INTENT_FIELD: ("Link", names.TRIAGE_SUB_INTENT, 0, 0),
        names.TRIAGE_SENTIMENT_FIELD: ("Link", names.TRIAGE_SENTIMENT, 0, 0),
        names.TRIAGE_LANGUAGE: ("Data", None, 0, 0),
        names.TRIAGE_PRIORITY: ("Select", "\nlow\nnormal\nhigh\nurgent", 0, 0),
        names.TRIAGE_SUMMARY: ("Small Text", None, 0, 0),
        names.TRIAGE_INTENT_CONFIDENCE: ("Float", None, 0, 0),
        names.TRIAGE_SENTIMENT_CONFIDENCE: ("Float", None, 0, 0),
        names.TRIAGE_LANGUAGE_CONFIDENCE: ("Float", None, 0, 0),
    },
    "HD View": {
        names.VIEW_TEAM_RESTRICTED: ("Check", None, 0, 0),
        names.VIEW_TEAMS: ("Table", names.VIEW_TEAM, 0, 0),
        names.VIEW_DISABLED: ("Check", None, 0, 0),
    },
}

CHILD_TABLES = {
    names.TRIGGER_ACTION,
    names.AUTOMATION_ACTION,
    names.MACRO_ACTION,
    names.MACRO_TEAM,
    names.VIEW_TEAM,
}


class TestDataModel(IntegrationTestCase):
    def test_fields_match_the_contract(self):
        for doctype, fields in MODEL.items():
            meta = frappe.get_meta(doctype)
            for fieldname, (fieldtype, options, reqd, unique) in fields.items():
                with self.subTest(doctype=doctype, fieldname=fieldname):
                    field = meta.get_field(fieldname)
                    self.assertIsNotNone(field, f"{doctype}.{fieldname} is missing")
                    self.assertEqual(field.fieldtype, fieldtype)
                    if options is not None:
                        self.assertEqual(field.options, options)
                    self.assertEqual(field.reqd, reqd)
                    self.assertEqual(field.unique, unique)

    def test_no_data_fields_beyond_the_contract(self):
        """A field added to an app doctype is a contract change: add it to MODEL."""
        for doctype, fields in MODEL.items():
            if doctype.startswith("HD "):
                continue
            with self.subTest(doctype=doctype):
                meta = frappe.get_meta(doctype)
                fields_in_meta = {
                    f.fieldname for f in meta.fields if f.fieldtype not in frappe.model.display_fieldtypes
                }
                self.assertEqual(fields_in_meta, set(fields))

    def test_child_tables_and_single(self):
        for doctype in MODEL:
            if doctype.startswith("HD "):
                continue
            with self.subTest(doctype=doctype):
                meta = frappe.get_meta(doctype)
                self.assertEqual(bool(meta.istable), doctype in CHILD_TABLES)
                self.assertEqual(bool(meta.issingle), doctype == names.SETTINGS)

    def test_intents_are_named_by_title_unless_named_explicitly(self):
        for doctype in (names.TRIAGE_INTENT, names.TRIAGE_SUB_INTENT):
            with self.subTest(doctype=doctype):
                by_title = frappe.get_doc({"doctype": doctype, "title": "_hdx_test_ Refund request"}).insert()
                self.assertEqual(by_title.name, "_hdx_test_ Refund request")
                # Named by an explicit key, with the title kept for display.
                named = frappe.get_doc(
                    {"doctype": doctype, "name": "_hdx_test_refund_key", "title": "_hdx_test_ Refund"}
                )
                named.flags.name_set = True
                named.insert()
                self.assertEqual(named.name, "_hdx_test_refund_key")
                self.assertEqual(frappe.db.get_value(doctype, named.name, "title"), "_hdx_test_ Refund")
                frappe.db.rollback()

    def test_settings_defaults(self):
        defaults = {f.fieldname: f.default for f in frappe.get_meta(names.SETTINGS).fields}
        self.assertEqual(defaults["automations_enabled"], "1")
        self.assertEqual(defaults["ai_enabled"], "0")
        self.assertEqual(defaults["auto_triage_on_create"], "1")
        self.assertEqual(defaults["require_triage_before_triggers"], "0")
        self.assertEqual(defaults["lock_timeout_minutes"], "3")
        self.assertEqual(defaults["block_macros_while_pending"], "0")
        self.assertEqual(defaults["provider"], "OpenAI-compatible")

    def test_indexes_exist(self):
        for doctype, index_name, _columns in INDEXES:
            with self.subTest(index=index_name):
                self.assertTrue(frappe.db.has_index(f"tab{doctype}", index_name))
        for fieldname in (names.STATUS_CHANGED_ON, names.SOLVED_ON, names.DIRECT_CLOSED_ON):
            with self.subTest(index=fieldname):
                self.assertTrue(frappe.db.get_column_index("tabHD Ticket", fieldname))
