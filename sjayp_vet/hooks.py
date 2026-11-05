app_name = "sjayp_vet"
app_title = "Sjayp Vet"
app_publisher = "Saint-John Peter"
app_description = "Veterinary telemedicine platform"
app_email = "sjaypeter.sjp@gmail.com"
app_license = "mit"

export_python_type_annotations = True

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

website_route_rules = [
	{"from_route": "/vet/<path:app_path>", "to_route": "vet"},
]

# NDPA: what Frappe's Personal Data Deletion Request redacts. Consult and clinical records
# are kept for veterinary record-keeping; they stay linked to the anonymised owner.
user_data_fields = [
	{
		"doctype": "Pet Owner",
		"filter_by": "user",
		"redact_fields": ["full_name", "phone", "lga", "address"],
		"partial": 1,
	},
]

doc_events = {
	"Vet Review": {
		"validate": "sjayp_vet.reviews.validate_review",
		"on_update": "sjayp_vet.reviews.on_review_change",
		"on_trash": "sjayp_vet.reviews.on_review_trash",
	},
	"Vet Strike": {
		"after_insert": "sjayp_vet.strikes.after_strike",
	},
}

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
	"Consultation Message": "sjayp_vet.permissions.consultation_message_query",
	"Vet Review": "sjayp_vet.permissions.vet_review_query",
	"Vet Strike": "sjayp_vet.permissions.vet_strike_query",
	"Vet Payout": "sjayp_vet.permissions.vet_payout_query",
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
	"Consultation Message": "sjayp_vet.permissions.consultation_message_has_permission",
	"Vet Review": "sjayp_vet.permissions.vet_review_has_permission",
	"Vet Strike": "sjayp_vet.permissions.vet_strike_has_permission",
	"Vet Payout": "sjayp_vet.permissions.vet_payout_has_permission",
}

scheduler_events = {
	"cron": {
		"*/5 * * * *": [
			"sjayp_vet.tasks.every_five_minutes",
			"sjayp_vet.tasks.send_notifications",
			"sjayp_vet.tasks.watch_attendance",
		],
		"0 10 * * *": ["sjayp_vet.tasks.weekly_payouts"],
	},
	"hourly": ["sjayp_vet.tasks.hourly", "sjayp_vet.tasks.payouts_hourly"],
	"daily": ["sjayp_vet.tasks.daily"],
}
