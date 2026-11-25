app_name = "frappe_helpdesk_essentials"
app_title = "Frappe Helpdesk Essentials by rtCamp"
app_publisher = "rtCamp"
app_description = "Triggers, automations, macros, team views and AI triage for Frappe Helpdesk"
app_email = "frappe@rtcamp.com"
app_license = "agpl-3.0"

required_apps = ["helpdesk"]

after_install = "frappe_helpdesk_essentials.install.setup"
after_migrate = "frappe_helpdesk_essentials.install.setup"
before_uninstall = "frappe_helpdesk_essentials.install.teardown"

permission_query_conditions = {
    "HD View": "frappe_helpdesk_essentials.views.permissions.permission_query",
    "HDX Macro": "frappe_helpdesk_essentials.helpdesk_essentials.doctype.hdx_macro.hdx_macro.permission_query",
    "HDX Triage Log": "frappe_helpdesk_essentials.ai_triage.permissions.permission_query",
}

has_permission = {
    "HD View": "frappe_helpdesk_essentials.views.permissions.has_permission",
    "HDX Macro": "frappe_helpdesk_essentials.helpdesk_essentials.doctype.hdx_macro.hdx_macro.has_permission",
    "HDX Triage Log": "frappe_helpdesk_essentials.ai_triage.permissions.has_permission",
}

doc_events = {
    "HD View": {
        "validate": "frappe_helpdesk_essentials.views.permissions.validate",
    },
    # rules.triggers starts trigger runs and rules.status keeps the status timestamps. ai_triage.gate sets the
    # Pending status, queues the job and freezes agent writes while a held "created" pass waits for triage. With
    # AI triage off, only the log cleanup on ticket delete and ai_triage.visibility still act.
    "HD Ticket": {
        "before_validate": [
            "frappe_helpdesk_essentials.rules.triggers.ticket_before_validate",
            "frappe_helpdesk_essentials.rules.status.before_validate",
            "frappe_helpdesk_essentials.ai_triage.gate.ticket_before_validate",
        ],
        "after_insert": "frappe_helpdesk_essentials.ai_triage.gate.ticket_after_insert",
        "on_update": "frappe_helpdesk_essentials.rules.triggers.ticket_on_update",
        # The last save step: drops the AI fields a customer may not read from the returned ticket.
        "on_change": "frappe_helpdesk_essentials.ai_triage.visibility.ticket_on_change",
        "on_trash": "frappe_helpdesk_essentials.ai_triage.gate.ticket_on_trash",
    },
    "Version": {
        "before_insert": "frappe_helpdesk_essentials.ai_triage.visibility.version_before_insert",
    },
    "Communication": {
        "validate": "frappe_helpdesk_essentials.ai_triage.gate.communication_validate",
        "before_insert": "frappe_helpdesk_essentials.rules.triggers.communication_before_insert",
        "after_insert": "frappe_helpdesk_essentials.rules.triggers.communication_after_insert",
        "on_update": "frappe_helpdesk_essentials.rules.triggers.communication_on_update",
    },
    # Helpdesk's internal notes. The handlers ignore every other Comment.
    "Comment": {
        "before_insert": "frappe_helpdesk_essentials.ai_triage.gate.comment_before_insert",
        "after_insert": "frappe_helpdesk_essentials.rules.triggers.comment_after_insert",
    },
    "Tag Link": {
        "after_insert": "frappe_helpdesk_essentials.rules.triggers.tag_link_changed",
        "on_trash": "frappe_helpdesk_essentials.rules.triggers.tag_link_changed",
    },
    "ToDo": {
        "on_update": "frappe_helpdesk_essentials.rules.triggers.todo_on_update",
    },
}

scheduler_events = {
    "hourly_long": [
        "frappe_helpdesk_essentials.rules.automation.execute",
    ],
    "daily": [
        "frappe_helpdesk_essentials.ai_triage.gate.release_expired_passes",
    ],
}

# Automatically update python controller files with type annotations for this app.
export_python_type_annotations = True

# App hooks read by frappe_helpdesk_essentials.common.registry. AI triage's handlers do nothing while it is off.
hdx_defer_created_pass = ["frappe_helpdesk_essentials.ai_triage.gate.defer_created_pass"]
hdx_macro_before_apply = ["frappe_helpdesk_essentials.ai_triage.macros.before_apply"]
