"""Consultation lifecycle for vets, and the rules for clinical records."""

import frappe
from frappe import _
from frappe.utils import add_days, cint, now_datetime

from sjayp_vet import booking, meet

EDITABLE_STATUSES = ("In Progress", "Awaiting Notes", "Completed")

# outcome: DocTypes, any one of which must have a submitted record for the consult
OUTCOME_DOCUMENTS = {
	"Prescription issued": ("Vet Prescription",),
	"Referred": ("Referral",),
	"Needs physical exam": ("Referral",),
}


def require_editable(consult):
	if consult.status not in EDITABLE_STATUSES:
		frappe.throw(
			_(
				"Clinical records can be written once the consultation has started, and not after it is closed."
			)
		)


def apply_consult_details(doc):
	"""Copy vet, owner and pet details from the consult onto a prescription or referral."""
	consult = frappe.get_doc("Teleconsultation", doc.consult)
	require_editable(consult)
	vet = frappe.db.get_value("Veterinarian", consult.vet, ["full_name", "vcn_registration_no"], as_dict=True)
	doc.update(
		{
			"vet": consult.vet,
			"vet_name": vet.full_name,
			"vcn_registration_no": vet.vcn_registration_no,
			"consult_date": consult.scheduled_start,
			"pet_owner": consult.pet_owner,
			"owner_name": frappe.db.get_value("Pet Owner", consult.pet_owner, "full_name"),
			"pet": consult.pet,
		}
	)
	if consult.pet:
		doc.update(
			frappe.db.get_value(
				"Pet", consult.pet, ["pet_name", "species", "breed", "weight_kg"], as_dict=True
			)
		)
	return consult


def start(consult):
	if consult.status != "Confirmed":
		frappe.throw(_("Only a confirmed consultation can be started."))
	if not meet.can_join(consult):
		frappe.throw(_("You can start the consultation from its join window."))
	now = now_datetime()
	consult.update({"status": "In Progress", "started_on": now})
	if not consult.vet_joined_at:
		consult.vet_joined_at = now
	consult.save(ignore_permissions=True)
	return consult.status


def end(consult):
	if consult.status != "In Progress":
		frappe.throw(_("Only a consultation in progress can be ended."))
	consult.update({"status": "Awaiting Notes", "ended_on": now_datetime()})
	consult.save(ignore_permissions=True)
	return consult.status


def complete(consult):
	if consult.status not in ("In Progress", "Awaiting Notes"):
		frappe.throw(_("This consultation can't be completed from {0}.").format(consult.status))
	note = frappe.db.get_value("Consult Note", consult.name, ["assessment", "outcome"], as_dict=True)
	if not note or not (note.assessment or "").strip() or not note.outcome:
		frappe.throw(_("Write the assessment and choose an outcome in the clinical notes first."))

	required = OUTCOME_DOCUMENTS.get(note.outcome)
	if required and not any(
		frappe.db.exists(doctype, {"consult": consult.name, "docstatus": 1}) for doctype in required
	):
		frappe.throw(_("Outcome '{0}' needs a submitted {1}.").format(note.outcome, " or ".join(required)))

	now = now_datetime()
	consult.update(
		{
			"status": "Completed",
			"completed_on": now,
			"ended_on": consult.ended_on or now,
			"outcome": note.outcome,
			"follow_up_until": add_days(now, cint(booking.settings().chat_window_days)),
		}
	)
	consult.save(ignore_permissions=True)  # Phase 10 notifies the owner; Phase 11 schedules the payout
	return consult.status


def open_note(consult):
	if not frappe.db.exists("Consult Note", consult.name):
		frappe.get_doc({"doctype": "Consult Note", "consult": consult.name}).insert(ignore_permissions=True)
	return consult.name


def close_finished():
	"""Completed consults whose follow-up window has ended become Closed (records and chat lock)."""
	names = frappe.get_all(
		"Teleconsultation",
		filters={"status": "Completed", "follow_up_until": ["<", now_datetime()]},
		pluck="name",
	)
	for name in names:
		frappe.db.set_value("Teleconsultation", name, "status", "Closed")
	return names
