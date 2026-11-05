import frappe
from frappe import _
from frappe.rate_limiter import rate_limit

from sjayp_vet import booking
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
	return frappe.get_all(
		"Teleconsultation",
		filters={"pet_owner": current_owner(), "status": ["!=", "Expired"]},
		fields=list(SUMMARY_FIELDS),
		order_by="scheduled_start desc",
		limit=50,
	)


@frappe.whitelist(methods=["POST"])
def cancel(consult: str, reason: str | None = None):
	_own_consult(consult)
	return booking.cancel(consult, "Owner", reason)


@frappe.whitelist(methods=["POST"])
def reschedule(consult: str, scheduled_start: str):
	_own_consult(consult)
	return booking.reschedule(consult, scheduled_start)


@frappe.whitelist(methods=["POST"])
def vet_cancel(consult: str, reason: str):
	vet = vet_of()
	if not vet or frappe.db.get_value("Teleconsultation", consult, "vet") != vet:
		frappe.throw(_("Not permitted."), frappe.PermissionError)
	return booking.cancel(consult, "Vet", require_reason(reason))
