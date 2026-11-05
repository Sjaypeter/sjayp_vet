import frappe
from frappe import _
from frappe.rate_limiter import rate_limit

from sjayp_vet import booking, chat
from sjayp_vet.api.pets import _current_owner as current_owner
from sjayp_vet.permissions import vet_of
from sjayp_vet.telemedicine.doctype.veterinarian.veterinarian import require_reason

SUMMARY_FIELDS = (
	"name",
	"status",
	"vet",
	"pet",
	"consultation_type",
	"scheduled_start",
	"scheduled_end",
	"hold_expires_at",
	"fee",
	"payment_status",
	"refund_status",
)


def _own_consult(consult):
	if frappe.db.get_value("Teleconsultation", consult, "pet_owner") != current_owner():
		frappe.throw(_("Not permitted."), frappe.PermissionError)


@frappe.whitelist(methods=["POST"])
@rate_limit(limit=20, seconds=60 * 60)
def create_hold(
	vet: str,
	consultation_type: str,
	scheduled_start: str,
	pet: str | None = None,
	parent_consult: str | None = None,
	chief_complaint: str | None = None,
	symptom_duration: str | None = None,
):
	doc = booking.create_hold(
		current_owner(),
		vet,
		consultation_type,
		scheduled_start,
		pet,
		parent_consult,
		chief_complaint,
		symptom_duration,
	)
	return {k: doc.get(k) for k in SUMMARY_FIELDS}


@frappe.whitelist()
def my_consults():
	rows = frappe.get_all(
		"Teleconsultation",
		filters={"pet_owner": current_owner(), "status": ["!=", "Expired"]},
		fields=[*SUMMARY_FIELDS, "outcome", "follow_up_until"],
		order_by="scheduled_start desc",
		limit=50,
	)
	names = [r.name for r in rows]
	vets = list({r.vet for r in rows})
	pets = list({r.pet for r in rows if r.pet})
	vet_names = (
		dict(
			frappe.get_all(
				"Veterinarian", filters={"name": ["in", vets]}, fields=["name", "full_name"], as_list=True
			)
		)
		if vets
		else {}
	)
	pet_names = (
		dict(frappe.get_all("Pet", filters={"name": ["in", pets]}, fields=["name", "pet_name"], as_list=True))
		if pets
		else {}
	)
	reviewed = (
		set(frappe.get_all("Vet Review", filters={"consult": ["in", names]}, pluck="consult"))
		if names
		else set()
	)
	unread = chat.unread_counts(names, "Owner")
	for row in rows:
		row.vet_name = vet_names.get(row.vet)
		row.pet_name = pet_names.get(row.pet)
		row.unread = unread.get(row.name, 0)
		row.reviewed = row.name in reviewed
	return rows


@frappe.whitelist(methods=["POST"])
@rate_limit(limit=20, seconds=60 * 60)
def cancel(consult: str, reason: str | None = None):
	_own_consult(consult)
	return booking.cancel(consult, "Owner", reason)


@frappe.whitelist(methods=["POST"])
@rate_limit(limit=10, seconds=60 * 60)
def reschedule(consult: str, scheduled_start: str):
	_own_consult(consult)
	return booking.reschedule(consult, scheduled_start)


@frappe.whitelist(methods=["POST"])
@rate_limit(limit=20, seconds=60 * 60)
def vet_cancel(consult: str, reason: str):
	vet = vet_of()
	if not vet or frappe.db.get_value("Teleconsultation", consult, "vet") != vet:
		frappe.throw(_("Not permitted."), frappe.PermissionError)
	return booking.cancel(consult, "Vet", require_reason(reason))
