"""After migrate, re-apply the fields, permissions and indexes the app adds to Helpdesk's doctypes."""

from frappe_helpdesk_extended.install import setup


def after_migrate() -> None:
    setup()
