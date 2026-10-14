"""Migrate hooks: re-apply the fields and indexes the app adds to Helpdesk's doctypes (idempotent)."""

from frappe_helpdesk_extended.install import setup


def after_migrate() -> None:
    setup()
