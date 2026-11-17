app_name = "frappe_helpdesk_essentials"
app_title = "Frappe Helpdesk Essentials by rtCamp"
app_publisher = "rtCamp"
app_description = "Triggers, automations, macros, team views and AI triage for Frappe Helpdesk"
app_email = "frappe@rtcamp.com"
app_license = "agpl-3.0"

# Apps
# ------------------

required_apps = ["helpdesk"]

# Each item in the list will be shown as an app in the apps page
# add_to_apps_screen = [
# 	{
# 		"name": "frappe_helpdesk_essentials",
# 		"logo": "/assets/frappe_helpdesk_essentials/logo.png",
# 		"title": "Frappe Helpdesk Essentials by rtCamp",
# 		"route": "/frappe_helpdesk_essentials",
# 		"has_permission": "frappe_helpdesk_essentials.api.permission.has_app_permission"
# 	}
# ]

# Includes in <head>
# ------------------

# include js, css files in header of desk.html
# app_include_css = "/assets/frappe_helpdesk_essentials/css/frappe_helpdesk_essentials.css"
# app_include_js = "/assets/frappe_helpdesk_essentials/js/frappe_helpdesk_essentials.js"

# include js, css files in header of web template
# web_include_css = "/assets/frappe_helpdesk_essentials/css/frappe_helpdesk_essentials.css"
# web_include_js = "/assets/frappe_helpdesk_essentials/js/frappe_helpdesk_essentials.js"

# include custom scss in every website theme (without file extension ".scss")
# website_theme_scss = "frappe_helpdesk_essentials/public/scss/website"

# include js, css files in header of web form
# webform_include_js = {"doctype": "public/js/doctype.js"}
# webform_include_css = {"doctype": "public/css/doctype.css"}

# include js in page
# page_js = {"page" : "public/js/file.js"}

# include js in doctype views
# doctype_js = {"doctype" : "public/js/doctype.js"}
# doctype_list_js = {"doctype" : "public/js/doctype_list.js"}
# doctype_tree_js = {"doctype" : "public/js/doctype_tree.js"}
# doctype_calendar_js = {"doctype" : "public/js/doctype_calendar.js"}

# Svg Icons
# ------------------
# include app icons in desk
# app_include_icons = "frappe_helpdesk_essentials/public/icons.svg"

# Home Pages
# ----------

# application home page (will override Website Settings)
# home_page = "login"

# website user home page (by Role)
# role_home_page = {
# 	"Role": "home_page"
# }

# Generators
# ----------

# automatically create page for each record of this doctype
# website_generators = ["Web Page"]

# automatically load and sync documents of this doctype from downstream apps
# importable_doctypes = [doctype_1]

# Jinja
# ----------

# add methods and filters to jinja environment
# jinja = {
# 	"methods": "frappe_helpdesk_essentials.utils.jinja_methods",
# 	"filters": "frappe_helpdesk_essentials.utils.jinja_filters"
# }

# Installation
# ------------

# before_install = "frappe_helpdesk_essentials.install.before_install"
after_install = "frappe_helpdesk_essentials.install.after_install"
after_migrate = "frappe_helpdesk_essentials.migrate.after_migrate"

# Uninstallation
# ------------

before_uninstall = "frappe_helpdesk_essentials.install.before_uninstall"
# after_uninstall = "frappe_helpdesk_essentials.uninstall.after_uninstall"

# Integration Setup
# ------------------
# To set up dependencies/integrations with other apps
# Name of the app being installed is passed as an argument

# before_app_install = "frappe_helpdesk_essentials.utils.before_app_install"
# after_app_install = "frappe_helpdesk_essentials.utils.after_app_install"

# Integration Cleanup
# -------------------
# To clean up dependencies/integrations with other apps
# Name of the app being uninstalled is passed as an argument

# before_app_uninstall = "frappe_helpdesk_essentials.utils.before_app_uninstall"
# after_app_uninstall = "frappe_helpdesk_essentials.utils.after_app_uninstall"

# Build
# ------------------
# To hook into the build process

# after_build = "frappe_helpdesk_essentials.build.after_build"

# Desk Notifications
# ------------------
# See frappe.core.notifications.get_notification_config

# notification_config = "frappe_helpdesk_essentials.notifications.get_notification_config"

# Permissions
# -----------
# Permissions evaluated in scripted ways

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

# Document Events
# ---------------
# Hook on document methods and events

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
    "HD Ticket Comment": {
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

# Scheduled Tasks
# ---------------

scheduler_events = {
    "hourly_long": [
        "frappe_helpdesk_essentials.rules.automation.execute",
    ],
    "daily": [
        "frappe_helpdesk_essentials.ai_triage.gate.release_expired_passes",
    ],
}

# Testing
# -------

# before_tests = "frappe_helpdesk_essentials.install.before_tests"

# Extend DocType Class
# ------------------------------
#
# Specify custom mixins to extend the standard doctype controller.
# extend_doctype_class = {
# 	"Task": "frappe_helpdesk_essentials.custom.task.CustomTaskMixin"
# }

# Overriding Methods
# ------------------------------
#
override_whitelisted_methods = {
    # Stock get_one reads the ticket with SELECT *, which ignores the AI fields' permission level.
    "helpdesk.helpdesk.doctype.hd_ticket.api.get_one": "frappe_helpdesk_essentials.ai_triage.visibility.get_one",
}
#
# each overriding function accepts a `data` argument;
# generated from the base implementation of the doctype dashboard,
# along with any modifications made in other Frappe apps
# override_doctype_dashboards = {
# 	"Task": "frappe_helpdesk_essentials.task.get_dashboard_data"
# }

# exempt linked doctypes from being automatically cancelled
#
# auto_cancel_exempted_doctypes = ["Auto Repeat"]

# Ignore links to specified DocTypes when deleting documents
# -----------------------------------------------------------

# ignore_links_on_delete = ["Communication", "ToDo"]

# Request Events
# ----------------
# before_request = ["frappe_helpdesk_essentials.utils.before_request"]
# after_request = ["frappe_helpdesk_essentials.utils.after_request"]

# Job Events
# ----------
# before_job = ["frappe_helpdesk_essentials.utils.before_job"]
# after_job = ["frappe_helpdesk_essentials.utils.after_job"]

# User Data Protection
# --------------------

# user_data_fields = [
# 	{
# 		"doctype": "{doctype_1}",
# 		"filter_by": "{filter_by}",
# 		"redact_fields": ["{field_1}", "{field_2}"],
# 		"partial": 1,
# 	},
# 	{
# 		"doctype": "{doctype_2}",
# 		"filter_by": "{filter_by}",
# 		"partial": 1,
# 	},
# 	{
# 		"doctype": "{doctype_3}",
# 		"strict": False,
# 	},
# 	{
# 		"doctype": "{doctype_4}"
# 	}
# ]

# Authentication and authorization
# --------------------------------

# auth_hooks = [
# 	"frappe_helpdesk_essentials.auth.validate"
# ]

# Automatically update python controller files with type annotations for this app.
export_python_type_annotations = True

# default_log_clearing_doctypes = {
# 	"Logging DocType Name": 30  # days to retain logs
# }

# Translation
# ------------
# List of apps whose translatable strings should be excluded from this app's translations.
# ignore_translatable_strings_from = []

# App hooks read by frappe_helpdesk_essentials.common.registry. AI triage's handlers do nothing while it is off.
hdx_defer_created_pass = ["frappe_helpdesk_essentials.ai_triage.gate.defer_created_pass"]
hdx_macro_before_apply = ["frappe_helpdesk_essentials.ai_triage.macros.before_apply"]
