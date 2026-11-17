import frappe
from frappe.tests import IntegrationTestCase

from frappe_helpdesk_essentials import install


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


class TestBackfill(IntegrationTestCase):
    def test_tickets_from_before_the_app_get_status_timestamps(self):
        from frappe_helpdesk_essentials.common import names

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
