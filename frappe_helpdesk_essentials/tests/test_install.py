import frappe
from frappe.permissions import add_permission
from frappe.tests import IntegrationTestCase
from helpdesk.consts import TICKET_INTERNAL_FIELD_PERMLEVEL

from frappe_helpdesk_essentials import install
from frappe_helpdesk_essentials.common import names
from frappe_helpdesk_essentials.patches import remove_triage_permlevel_1_rows


class TestSetup(IntegrationTestCase):
    def test_setup_is_repeatable(self):
        """after_migrate runs setup on every migrate."""
        install.setup()
        install.setup()
        for doctype, fields in install.CUSTOM_FIELDS.items():
            for field in fields:
                with self.subTest(field=field["fieldname"]):
                    self.assertEqual(
                        frappe.db.count("Custom Field", {"dt": doctype, "fieldname": field["fieldname"]}), 1
                    )

    def test_ai_fields_use_helpdesks_agent_only_level_and_no_permission_rows(self):
        """Helpdesk grants its agent-only level itself; the app writes no Custom DocPerm, which would freeze
        HD Ticket's permissions on a site that has none."""
        perms_before = frappe.db.count("Custom DocPerm", {"parent": "HD Ticket"})
        install.setup()
        self.assertEqual(frappe.db.count("Custom DocPerm", {"parent": "HD Ticket"}), perms_before)
        meta = frappe.get_meta("HD Ticket")
        for fieldname in names.TRIAGE_TICKET_FIELDS.values():
            with self.subTest(fieldname=fieldname):
                self.assertEqual(meta.get_field(fieldname).permlevel, TICKET_INTERNAL_FIELD_PERMLEVEL)
        frappe.db.rollback()

    def test_patch_removes_the_level_1_rows_only(self):
        add_permission("HD Ticket", "Agent", 1)
        level_0 = frappe.db.count("Custom DocPerm", {"parent": "HD Ticket", "permlevel": 0})
        remove_triage_permlevel_1_rows.execute()
        self.assertFalse(frappe.db.exists("Custom DocPerm", {"parent": "HD Ticket", "permlevel": 1}))
        self.assertEqual(frappe.db.count("Custom DocPerm", {"parent": "HD Ticket", "permlevel": 0}), level_0)
        frappe.db.rollback()


class TestBackfill(IntegrationTestCase):
    def test_tickets_from_before_the_app_get_status_timestamps(self):
        from .utils import make_ticket

        older, kept = make_ticket("older"), make_ticket("kept")
        frappe.db.set_value(
            "HD Ticket",
            older.name,
            {names.STATUS_CHANGED_ON: None, names.SOLVED_ON: None, "status": "Resolved", "status_category": "Resolved"},
        )
        frappe.db.set_value("HD Ticket", kept.name, names.STATUS_CHANGED_ON, "2020-01-01 00:00:00")
        install.backfill_status_timestamps()
        older_values = frappe.db.get_value(
            "HD Ticket", older.name, ["modified", names.STATUS_CHANGED_ON, names.SOLVED_ON], as_dict=True
        )
        self.assertEqual(older_values[names.STATUS_CHANGED_ON], older_values.modified)
        self.assertEqual(older_values[names.SOLVED_ON], older_values.modified)
        self.assertEqual(
            str(frappe.db.get_value("HD Ticket", kept.name, names.STATUS_CHANGED_ON)), "2020-01-01 00:00:00"
        )
        frappe.db.rollback()
