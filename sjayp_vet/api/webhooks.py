import json

import frappe
from frappe import _

from sjayp_vet import payments
from sjayp_vet.integrations import paystack as paystack_client


def process_event(raw_body, signature):
	if not paystack_client.valid_signature(raw_body, signature):
		frappe.throw(_("Invalid signature."), frappe.PermissionError)
	event = json.loads(raw_body)
	kind, data = event.get("event"), event.get("data") or {}
	if kind == "charge.success":
		# Never trust the webhook body for money: re-verify with Paystack.
		payments.apply_verified_payment(paystack_client.verify_transaction(data["reference"]))
	elif kind in ("refund.processed", "refund.failed"):
		payments.apply_refund_event(kind, data)


# Security review: Paystack webhook, so it must accept guests. Every request is authenticated
# with an HMAC-SHA512 signature over the raw body, and charges are re-verified with Paystack.
@frappe.whitelist(allow_guest=True, methods=["POST"])  # nosemgrep
def paystack():
	process_event(frappe.request.get_data(), frappe.get_request_header("X-Paystack-Signature"))
	return {"status": "ok"}
