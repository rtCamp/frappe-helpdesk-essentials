app_name = "helpdesk_extended"
app_title = "Helpdesk Extended"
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
# 		"name": "helpdesk_extended",
# 		"logo": "/assets/helpdesk_extended/logo.png",
# 		"title": "Helpdesk Extended",
# 		"route": "/helpdesk_extended",
# 		"has_permission": "helpdesk_extended.api.permission.has_app_permission"
# 	}
# ]

# Includes in <head>
# ------------------

# include js, css files in header of desk.html
# app_include_css = "/assets/helpdesk_extended/css/helpdesk_extended.css"
# app_include_js = "/assets/helpdesk_extended/js/helpdesk_extended.js"

# include js, css files in header of web template
# web_include_css = "/assets/helpdesk_extended/css/helpdesk_extended.css"
# web_include_js = "/assets/helpdesk_extended/js/helpdesk_extended.js"

# include custom scss in every website theme (without file extension ".scss")
# website_theme_scss = "helpdesk_extended/public/scss/website"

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
# app_include_icons = "helpdesk_extended/public/icons.svg"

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
# 	"methods": "helpdesk_extended.utils.jinja_methods",
# 	"filters": "helpdesk_extended.utils.jinja_filters"
# }

# Installation
# ------------

# before_install = "helpdesk_extended.install.before_install"
after_install = "helpdesk_extended.install.after_install"
after_migrate = "helpdesk_extended.install.after_migrate"

# Uninstallation
# ------------

before_uninstall = "helpdesk_extended.install.before_uninstall"
# after_uninstall = "helpdesk_extended.uninstall.after_uninstall"

# Integration Setup
# ------------------
# To set up dependencies/integrations with other apps
# Name of the app being installed is passed as an argument

# before_app_install = "helpdesk_extended.utils.before_app_install"
# after_app_install = "helpdesk_extended.utils.after_app_install"

# Integration Cleanup
# -------------------
# To clean up dependencies/integrations with other apps
# Name of the app being uninstalled is passed as an argument

# before_app_uninstall = "helpdesk_extended.utils.before_app_uninstall"
# after_app_uninstall = "helpdesk_extended.utils.after_app_uninstall"

# Build
# ------------------
# To hook into the build process

# after_build = "helpdesk_extended.build.after_build"

# Desk Notifications
# ------------------
# See frappe.core.notifications.get_notification_config

# notification_config = "helpdesk_extended.notifications.get_notification_config"

# Permissions
# -----------
# Permissions evaluated in scripted ways

permission_query_conditions = {
	"HD View": "helpdesk_extended.views.permissions.permission_query",
	"HDX Macro": "helpdesk_extended.helpdesk_extended.doctype.hdx_macro.hdx_macro.permission_query",
	"HDX Ticket Triage": "helpdesk_extended.ai_triage.permissions.permission_query",
}

has_permission = {
	"HD View": "helpdesk_extended.views.permissions.has_permission",
	"HDX Macro": "helpdesk_extended.helpdesk_extended.doctype.hdx_macro.hdx_macro.has_permission",
	"HDX Ticket Triage": "helpdesk_extended.ai_triage.permissions.has_permission",
}

# Document Events
# ---------------
# Hook on document methods and events

doc_events = {
	"HD View": {
		"validate": "helpdesk_extended.views.permissions.validate",
	},
	# Rules (helpdesk_extended.rules.triggers): what starts a trigger run, and the status timestamps.
	# AI triage (helpdesk_extended.ai_triage.gate): the triage row and job, and the agent freeze while a
	# held "created" pass waits for triage. Its handlers return at once while AI triage is off.
	"HD Ticket": {
		"before_insert": "helpdesk_extended.ai_triage.gate.ticket_before_insert",
		"before_validate": [
			"helpdesk_extended.rules.status.before_validate",
			"helpdesk_extended.ai_triage.gate.ticket_before_validate",
		],
		"after_insert": [
			"helpdesk_extended.rules.triggers.ticket_after_insert",
			"helpdesk_extended.ai_triage.gate.ticket_after_insert",
		],
		"on_update": "helpdesk_extended.rules.triggers.ticket_on_update",
		"on_trash": "helpdesk_extended.ai_triage.gate.ticket_on_trash",
	},
	"Communication": {
		"validate": "helpdesk_extended.ai_triage.gate.communication_validate",
		"before_insert": "helpdesk_extended.rules.triggers.communication_before_insert",
		"after_insert": "helpdesk_extended.rules.triggers.communication_after_insert",
		"on_update": "helpdesk_extended.rules.triggers.communication_on_update",
	},
	"HD Ticket Comment": {
		"before_insert": "helpdesk_extended.ai_triage.gate.comment_before_insert",
		"after_insert": "helpdesk_extended.rules.triggers.comment_after_insert",
	},
	"Tag Link": {
		"after_insert": "helpdesk_extended.rules.triggers.tag_link_changed",
		"on_trash": "helpdesk_extended.rules.triggers.tag_link_changed",
	},
	"ToDo": {
		"on_update": "helpdesk_extended.rules.triggers.todo_on_update",
	},
}

# Scheduled Tasks
# ---------------

scheduler_events = {
	"hourly_long": [
		"helpdesk_extended.rules.automation.execute",
	],
	"daily": [
		"helpdesk_extended.ai_triage.gate.release_expired_passes",
	],
}

# Testing
# -------

# before_tests = "helpdesk_extended.install.before_tests"

# Extend DocType Class
# ------------------------------
#
# Specify custom mixins to extend the standard doctype controller.
# extend_doctype_class = {
# 	"Task": "helpdesk_extended.custom.task.CustomTaskMixin"
# }

# Overriding Methods
# ------------------------------
#
# Stock list endpoints with the view filter registry applied (helpdesk_extended.views.overrides).
override_whitelisted_methods = {
	"helpdesk.api.doc.get_list_data": "helpdesk_extended.views.overrides.get_list_data",
	"helpdesk.api.doc.get_filterable_fields": "helpdesk_extended.views.overrides.get_filterable_fields",
	"helpdesk.helpdesk.doctype.hd_ticket.api.get_navigation_tickets": (
		"helpdesk_extended.views.overrides.get_navigation_tickets"
	),
}
#
# each overriding function accepts a `data` argument;
# generated from the base implementation of the doctype dashboard,
# along with any modifications made in other Frappe apps
# override_doctype_dashboards = {
# 	"Task": "helpdesk_extended.task.get_dashboard_data"
# }

# exempt linked doctypes from being automatically cancelled
#
# auto_cancel_exempted_doctypes = ["Auto Repeat"]

# Ignore links to specified DocTypes when deleting documents
# -----------------------------------------------------------

# ignore_links_on_delete = ["Communication", "ToDo"]

# Request Events
# ----------------
# before_request = ["helpdesk_extended.utils.before_request"]
# after_request = ["helpdesk_extended.utils.after_request"]

# Job Events
# ----------
# before_job = ["helpdesk_extended.utils.before_job"]
# after_job = ["helpdesk_extended.utils.after_job"]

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
# 	"helpdesk_extended.auth.validate"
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

# Registries (helpdesk_extended.common.registry); client apps add entries under the same keys.
# AI triage registers into each; its callables return nothing while AI triage is off.
hdx_view_filterable_fields = ["helpdesk_extended.ai_triage.views.filterable_fields"]
hdx_view_filter_resolvers = ["helpdesk_extended.ai_triage.views.filter_resolvers"]
hdx_rule_conditions = ["helpdesk_extended.ai_triage.rules.get_conditions"]
hdx_rule_actions = ["helpdesk_extended.ai_triage.rules.get_actions"]
hdx_defer_created_pass = ["helpdesk_extended.ai_triage.gate.defer_created_pass"]
hdx_macro_fields = ["helpdesk_extended.ai_triage.macros.get_macro_fields"]
hdx_macro_before_apply = ["helpdesk_extended.ai_triage.macros.before_apply"]
