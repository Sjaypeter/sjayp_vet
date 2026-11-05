app_name = "sjayp_vet"
app_title = "Sjayp Vet"
app_publisher = "Saint-John Peter"
app_description = "Veterinary Telemedicine Platform"
app_email = "Sjaypeter.sjp@gmail.com"
app_license = "mit"

# Apps
# ------------------

# required_apps = []

# Each item in the list will be shown as an app in the apps page
# add_to_apps_screen = [
# 	{
# 		"name": "sjayp_vet",
# 		"logo": "/assets/sjayp_vet/logo.png",
# 		"title": "Sjayp Vet",
# 		"route": "/sjayp_vet",
# 		"has_permission": "sjayp_vet.api.permission.has_app_permission",
# 	}
# ]

# The dock, the rail down the left of the desk, is a document rather than a hook. Author it in
# Manage Dock on a developer-mode site and press Export to App, and it is written to
# `sjayp_vet/dock/sjayp_vet/sjayp_vet.json` for git to carry. An app that ships none has no
# rail: its sidebar gets a switcher in the header instead.
#
# A companion app, one that extends a host app rather than standing on its own, says so with
# `mount_on` on that same record, and its entries are appended to the host's rail. Mounting keeps
# the companion off the apps screen, so it takes precedence over any add_to_apps_screen above.

# Includes in <head>
# ------------------

# include js, css files in header of desk.html
# app_include_css = "/assets/sjayp_vet/css/sjayp_vet.css"
# app_include_js = "/assets/sjayp_vet/js/sjayp_vet.js"

# include js, css files in header of web template
# web_include_css = "/assets/sjayp_vet/css/sjayp_vet.css"
# web_include_js = "/assets/sjayp_vet/js/sjayp_vet.js"

# include custom scss in every website theme (without file extension ".scss")
# website_theme_scss = "sjayp_vet/public/scss/website"

# include js, css files in header of web form
# webform_include_js = {"doctype": "public/js/doctype.js"}
# webform_include_css = {"doctype": "public/css/doctype.css"}

# include js in page
# page_js = {"page" : "public/js/file.js"}

# include js in doctype views
# doctype_js = {"doctype" : "public/js/doctype.js"}
# doctype_list_js = {"doctype" : "public/js/doctype_list.js"}
# doctype_kanban_js = {"doctype" : "public/js/doctype_kanban.js"}
# doctype_tree_js = {"doctype" : "public/js/doctype_tree.js"}
# doctype_calendar_js = {"doctype" : "public/js/doctype_calendar.js"}

# Svg Icons
# ------------------
# include app icons in desk
# app_include_icons = "sjayp_vet/public/icons.svg"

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
# 	"methods": "sjayp_vet.utils.jinja_methods",
# 	"filters": "sjayp_vet.utils.jinja_filters"
# }

# Installation
# ------------

# before_install = "sjayp_vet.install.before_install"
# after_install = "sjayp_vet.install.after_install"

# Uninstallation
# ------------

# before_uninstall = "sjayp_vet.uninstall.before_uninstall"
# after_uninstall = "sjayp_vet.uninstall.after_uninstall"

# Integration Setup
# ------------------
# To set up dependencies/integrations with other apps
# Name of the app being installed is passed as an argument

# before_app_install = "sjayp_vet.utils.before_app_install"
# after_app_install = "sjayp_vet.utils.after_app_install"

# Integration Cleanup
# -------------------
# To clean up dependencies/integrations with other apps
# Name of the app being uninstalled is passed as an argument

# before_app_uninstall = "sjayp_vet.utils.before_app_uninstall"
# after_app_uninstall = "sjayp_vet.utils.after_app_uninstall"

# Build
# ------------------
# To hook into the build process

# after_build = "sjayp_vet.build.after_build"

# Desk Notifications
# ------------------
# See frappe.core.notifications.get_notification_config

# notification_config = "sjayp_vet.notifications.get_notification_config"

# Awesome Bar
# -----------
# Extra search results: list of dicts with label, description, route, index.
# route: ["List", "ToDo"], "/desk/docs/some/page", or "https://example.com"
# awesomebar_search = ["sjayp_vet.search.awesomebar_results"]

# Permissions
# -----------
# Permissions evaluated in scripted ways

# permission_query_conditions = {
# 	"Event": "frappe.desk.doctype.event.event.get_permission_query_conditions",
# }
#
# has_permission = {
# 	"Event": "frappe.desk.doctype.event.event.has_permission",
# }

# Document Events
# ---------------
# Hook on document methods and events

# doc_events = {
# 	"*": {
# 		"on_update": "method",
# 		"on_cancel": "method",
# 		"on_trash": "method"
# 	}
# }

# Scheduled Tasks
# ---------------

# scheduler_events = {
# 	"all": [
# 		"sjayp_vet.tasks.all"
# 	],
# 	"daily": [
# 		"sjayp_vet.tasks.daily"
# 	],
# 	"hourly": [
# 		"sjayp_vet.tasks.hourly"
# 	],
# 	"weekly": [
# 		"sjayp_vet.tasks.weekly"
# 	],
# 	"monthly": [
# 		"sjayp_vet.tasks.monthly"
# 	],
# }

# Testing
# -------

# before_tests = "sjayp_vet.install.before_tests"

# Extend DocType Class
# ------------------------------
#
# Specify custom mixins to extend the standard doctype controller.
# extend_doctype_class = {
# 	"Task": "sjayp_vet.custom.task.CustomTaskMixin"
# }

# Overriding Methods
# ------------------------------
#
# override_whitelisted_methods = {
# 	"frappe.desk.doctype.event.event.get_events": "sjayp_vet.event.get_events"
# }
#
# each overriding function accepts a `data` argument;
# generated from the base implementation of the doctype dashboard,
# along with any modifications made in other Frappe apps
# override_doctype_dashboards = {
# 	"Task": "sjayp_vet.task.get_dashboard_data"
# }

# exempt linked doctypes from being automatically cancelled
#
# auto_cancel_exempted_doctypes = ["Auto Repeat"]

# Ignore links to specified DocTypes when deleting documents
# -----------------------------------------------------------

# ignore_links_on_delete = ["Communication", "ToDo"]

# Request Events
# ----------------
# before_request = ["sjayp_vet.utils.before_request"]
# after_request = ["sjayp_vet.utils.after_request"]

# Job Events
# ----------
# before_job = ["sjayp_vet.utils.before_job"]
# after_job = ["sjayp_vet.utils.after_job"]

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
# 	"sjayp_vet.auth.validate"
# ]

# Automatically update python controller files with type annotations for this app.
# export_python_type_annotations = True

# default_log_clearing_doctypes = {
# 	"Logging DocType Name": 30  # days to retain logs
# }

# Translation
# ------------
# List of apps whose translatable strings should be excluded from this app's translations.
# ignore_translatable_strings_from = []


after_install = "sjayp_vet.setup.install.after_install"

fixtures = [
	{
		"dt": "Role",
		"filters": [
			["name", "in", ["Platform Admin", "Vet Verifier", "Veterinarian", "Vet Applicant", "Pet Owner"]]
		],
	},
	{
		"dt": "Property Setter",
		"filters": [
			["doc_type", "in", ["Vet Prescription", "Referral"]],
			["property", "=", "default_print_format"],
		],
	},
]

permission_query_conditions = {
	"Pet Owner": "sjayp_vet.permissions.pet_owner_query",
	"Pet": "sjayp_vet.permissions.pet_query",
	"Veterinarian": "sjayp_vet.permissions.veterinarian_query",
	"Vet Time Off": "sjayp_vet.permissions.vet_time_off_query",
	"Teleconsultation": "sjayp_vet.permissions.teleconsultation_query",
	"Vet Google Connection": "sjayp_vet.permissions.vet_google_connection_query",
	"Consult Note": "sjayp_vet.permissions.consult_note_query",
	"Vet Prescription": "sjayp_vet.permissions.vet_prescription_query",
	"Referral": "sjayp_vet.permissions.referral_query",
}

has_permission = {
	"Pet Owner": "sjayp_vet.permissions.pet_owner_has_permission",
	"Pet": "sjayp_vet.permissions.pet_has_permission",
	"Veterinarian": "sjayp_vet.permissions.veterinarian_has_permission",
	"Vet Time Off": "sjayp_vet.permissions.vet_time_off_has_permission",
	"Teleconsultation": "sjayp_vet.permissions.teleconsultation_has_permission",
	"Vet Google Connection": "sjayp_vet.permissions.vet_google_connection_has_permission",
	"Consult Note": "sjayp_vet.permissions.consult_note_has_permission",
	"Vet Prescription": "sjayp_vet.permissions.vet_prescription_has_permission",
	"Referral": "sjayp_vet.permissions.referral_has_permission",
}

scheduler_events = {
	"cron": {"*/5 * * * *": ["sjayp_vet.tasks.every_five_minutes"]},
	"daily": ["sjayp_vet.tasks.daily"],
}

website_route_rules = [
	{"from_route": "/vet/<path:app_path>", "to_route": "vet"},
	{"from_route": "/sjayp_vet/<path:app_path>", "to_route": "sjayp_vet"},
]
