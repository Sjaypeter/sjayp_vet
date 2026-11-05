import frappe
from frappe import _
from frappe.rate_limiter import rate_limit

from sjayp_vet import payments
from sjayp_vet.api.pets import _current_owner as current_owner
from sjayp_vet.integrations import paystack


@frappe.whitelist(methods=["POST"])
@rate_limit(limit=20, seconds=60 * 60)
def init_payment(consult: str):
	if frappe.db.get_value("Teleconsultation", consult, "pet_owner") != current_owner():
		frappe.throw(_("Not permitted."), frappe.PermissionError)
	return payments.init_payment(consult)


@frappe.whitelist(methods=["POST"])
@rate_limit(limit=60, seconds=60 * 60)
def payment_status(reference: str):
	"""Called by the portal after Paystack redirects back. Re-verifies if the webhook hasn't landed yet."""
	payment = frappe.db.get_value(
		"Consultation Payment", reference, ["consult", "pet_owner", "status"], as_dict=True
	)
	if not payment or payment.pet_owner != current_owner():
		frappe.throw(_("Not permitted."), frappe.PermissionError)
	if payment.status == "Initialized":
		try:
			payments.apply_verified_payment(paystack.verify_transaction(reference))
		except paystack.PaystackError:
			pass  # the webhook or the expiry job will settle it
	return {
		"payment_status": frappe.db.get_value("Consultation Payment", reference, "status"),
		"consult": frappe.db.get_value(
			"Teleconsultation",
			payment.consult,
			["name", "status", "payment_status", "scheduled_start"],
			as_dict=True,
		),
	}
