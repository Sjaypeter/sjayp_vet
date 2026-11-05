"""NDPA tools for pet owners: export what we hold about them, and request deletion.

Deletion uses Frappe's Personal Data Deletion Request, which redacts the fields listed in
hooks.user_data_fields. Consultation and clinical records are kept (veterinary record-keeping),
linked to the now-anonymised owner record.
"""

import frappe
from frappe import _
from frappe.utils import now_datetime

TC = "Teleconsultation"
DELETION = "Personal Data Deletion Request"
ACTIVE = ("Pending Payment", "Confirmed", "In Progress", "Awaiting Notes", "No-Show Review")
CONSULT_FIELDS = [
	"name",
	"status",
	"vet",
	"pet",
	"consultation_type",
	"scheduled_start",
	"scheduled_end",
	"chief_complaint",
	"symptom_duration",
	"fee",
	"payment_status",
	"refund_status",
	"outcome",
	"completed_on",
]


def _docs(doctype, filters):
	return [
		frappe.get_doc(doctype, name).as_dict(no_default_fields=True)
		for name in frappe.get_all(doctype, filters=filters, pluck="name")
	]


def export(owner_name):
	account = frappe.db.get_value(
		"Pet Owner",
		owner_name,
		["user", "full_name", "phone", "state", "lga", "address", "ndpa_consent_at", "creation"],
		as_dict=True,
	)
	consults = frappe.get_all(
		TC, filters={"pet_owner": owner_name}, fields=CONSULT_FIELDS, order_by="scheduled_start"
	)
	names = [c.name for c in consults]
	by_consult = {"consult": ["in", names]}
	return {
		"exported_on": now_datetime(),
		"account": account,
		"pets": _docs("Pet", {"pet_owner": owner_name}),
		"consultations": consults,
		"visit_summaries": frappe.get_all(
			"Consult Note", filters=by_consult, fields=["consult", "outcome", "owner_summary"]
		)
		if names
		else [],
		"prescriptions": _docs("Vet Prescription", {**by_consult, "docstatus": 1}) if names else [],
		"referrals": _docs("Referral", {**by_consult, "docstatus": 1}) if names else [],
		"messages": frappe.get_all(
			"Consultation Message",
			filters=by_consult,
			fields=["consult", "sender_role", "body", "attachment", "creation"],
			order_by="creation",
		)
		if names
		else [],
		"reviews": frappe.get_all(
			"Vet Review",
			filters={"pet_owner": owner_name},
			fields=["consult", "rating", "comment", "creation"],
		),
		"payments": frappe.get_all(
			"Consultation Payment",
			filters={"pet_owner": owner_name},
			fields=["reference", "consult", "amount", "status", "paid_at", "channel"],
		),
	}


def deletion_status(owner_name):
	user = frappe.db.get_value("Pet Owner", owner_name, "user")
	request = frappe.db.get_value(
		DELETION, {"email": user}, ["name", "status", "creation"], as_dict=True, order_by="creation desc"
	)
	return request or {}


def request_deletion(owner_name):
	active = frappe.db.count(TC, {"pet_owner": owner_name, "status": ["in", list(ACTIVE)]})
	if active:
		frappe.throw(
			_("You have {0} active consultation(s). Finish or cancel them first, then ask again.").format(
				active
			)
		)
	current = deletion_status(owner_name)
	if current and current.get("status") != "Deleted":
		return current
	user = frappe.db.get_value("Pet Owner", owner_name, "user")
	doc = frappe.get_doc({"doctype": DELETION, "email": user}).insert(ignore_permissions=True)
	return {"name": doc.name, "status": doc.status, "creation": doc.creation}
