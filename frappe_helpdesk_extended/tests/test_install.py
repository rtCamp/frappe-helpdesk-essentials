import frappe
from frappe.tests import IntegrationTestCase

from frappe_helpdesk_extended import install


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
