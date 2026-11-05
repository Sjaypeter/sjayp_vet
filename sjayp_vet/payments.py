"""Checkout, confirmation, late payments and refunds for Teleconsultations.

Only a re-verified Paystack transaction (from the webhook, the status endpoint, hold
expiry or reconciliation) can mark a payment as successful.
"""

import json

import frappe
from frappe import _
from frappe.utils import add_days, cint, flt, get_datetime, get_url, now_datetime, time_diff_in_seconds, today

from sjayp_vet import booking
from sjayp_vet.integrations import paystack

CALLBACK_PATH = "/vet/payment"


# ---------- checkout ----------
def init_payment(consult):
	doc = frappe.get_doc("Teleconsultation", consult, for_update=True)
	if doc.status != "Pending Payment" or doc.payment_status == "Paid":
		frappe.throw(_("This booking can't be paid for now."))
	seconds_left = time_diff_in_seconds(doc.hold_expires_at, now_datetime())
	if seconds_left < cint(booking.settings().min_checkout_minutes) * 60:
		frappe.throw(_("Your slot hold is about to expire. Please pick the slot again."))

	existing = frappe.db.get_value(
		"Consultation Payment",
		{"consult": consult, "status": "Initialized"},
		["reference", "authorization_url", "access_code"],
		as_dict=True,
	)
	if existing:
		return existing

	reference = f"{consult}-{frappe.generate_hash(length=8)}"
	amount_kobo = paystack.to_kobo(doc.fee)
	data = paystack.initialize_transaction(
		email=frappe.db.get_value("Pet Owner", doc.pet_owner, "user"),
		amount_kobo=amount_kobo,
		reference=reference,
		callback_url=get_url(f"{CALLBACK_PATH}?reference={reference}"),
		metadata={"consult": consult, "pet_owner": doc.pet_owner},
	)
	frappe.get_doc(
		{
			"doctype": "Consultation Payment",
			"reference": reference,
			"consult": consult,
			"pet_owner": doc.pet_owner,
			"amount": doc.fee,
			"amount_kobo": amount_kobo,
			"status": "Initialized",
			"authorization_url": data["authorization_url"],
			"access_code": data.get("access_code"),
		}
	).insert(ignore_permissions=True)
	return {
		"reference": reference,
		"authorization_url": data["authorization_url"],
		"access_code": data.get("access_code"),
	}


# ---------- confirmation ----------
def _metadata(tx):
	meta = tx.get("metadata") or {}
	return json.loads(meta) if isinstance(meta, str) else meta


def _mismatch(payment, tx):
	if cint(tx.get("amount")) != cint(payment.amount_kobo):
		return f"Amount mismatch: Paystack {tx.get('amount')} kobo, expected {payment.amount_kobo}"
	if (tx.get("currency") or "").upper() != "NGN":
		return f"Currency mismatch: {tx.get('currency')}"
	if _metadata(tx).get("consult") != payment.consult:
		return f"Consult mismatch: {_metadata(tx).get('consult')}"
	return None


def apply_verified_payment(tx):
	"""Apply a transaction returned by Paystack's verify endpoint. Safe to call repeatedly."""
	reference = tx.get("reference")
	if not reference or not frappe.db.exists("Consultation Payment", reference):
		frappe.log_error(title="Paystack payment for unknown reference", message=frappe.as_json(tx))
		return None

	payment = frappe.get_doc("Consultation Payment", reference, for_update=True)
	if payment.status != "Initialized" or tx.get("status") != "success":
		return payment.status  # already handled, or not paid (yet)

	payment.raw_payload = frappe.as_json(tx)
	payment.verified_on = now_datetime()
	problem = _mismatch(payment, tx)
	if problem:
		payment.status, payment.note = "Failed", problem
		payment.save(ignore_permissions=True)
		frappe.log_error(title=f"Paystack payment {reference} rejected", message=problem)
		return payment.status

	payment.update(
		{
			"status": "Success",
			"paid_at": now_datetime(),
			"paystack_fee": flt(tx.get("fees")) / 100,
			"channel": tx.get("channel"),
		}
	)
	payment.save(ignore_permissions=True)

	consult = frappe.get_doc("Teleconsultation", payment.consult, for_update=True)
	if consult.payment_status != "Paid" and _can_confirm(consult):
		consult.update({"status": "Confirmed", "payment_status": "Paid", "paid_on": now_datetime()})
		consult.save(ignore_permissions=True)
		frappe.enqueue(
			"sjayp_vet.meet.ensure_meet", consult=consult.name, queue="short", enqueue_after_commit=True
		)  # Phase 10 adds the confirmation message
	else:
		_orphan(payment, consult)
	return payment.status


def _can_confirm(consult):
	if consult.status == "Pending Payment" and get_datetime(consult.hold_expires_at) > now_datetime():
		return True
	if consult.status not in ("Pending Payment", "Expired"):
		return False
	if get_datetime(consult.scheduled_start) <= now_datetime():
		return False
	# The hold lapsed: confirm only if nobody has taken the slot since.
	frappe.db.get_value("Veterinarian", consult.vet, "name", for_update=True)
	start, end = consult.scheduled_start, consult.scheduled_end
	if booking.busy_intervals(consult.vet, start, end, exclude=consult.name, for_update=True):
		return False
	return not booking.owner_has_conflict(consult.pet_owner, start, end, exclude=consult.name)


def _orphan(payment, consult):
	payment.status = "Orphaned"
	payment.note = f"Consult was {consult.status} / {consult.payment_status} when payment arrived"
	payment.save(ignore_permissions=True)
	if consult.status == "Pending Payment":
		consult.status = "Expired"
		consult.save(ignore_permissions=True)
	create_refund(
		payment.name, consult.name, _("Payment arrived after the slot was no longer available."), orphan=True
	)


# ---------- refunds ----------
def refund_consult(consult, reason):
	payment = frappe.db.get_value("Consultation Payment", {"consult": consult, "status": "Success"})
	return create_refund(payment, consult, reason) if payment else None


def create_refund(payment_name, consult, reason, orphan=False):
	existing = frappe.db.get_value(
		"Consultation Refund", {"payment": payment_name, "status": ["in", ["Pending", "Processed"]]}
	)
	if existing:
		return existing
	payment = frappe.get_doc("Consultation Payment", payment_name)
	refund = frappe.get_doc(
		{
			"doctype": "Consultation Refund",
			"payment": payment_name,
			"consult": consult,
			"amount": payment.amount,
			"amount_kobo": payment.amount_kobo,
			"reason": reason,
			"status": "Pending",
			"for_orphan_payment": 1 if orphan else 0,
		}
	).insert(ignore_permissions=True)
	frappe.enqueue(
		"sjayp_vet.payments.submit_refund", refund=refund.name, queue="short", enqueue_after_commit=True
	)
	return refund.name


def _set_consult_refund_status(refund, status):
	if refund.consult and not refund.for_orphan_payment:
		values = {"refund_status": status}
		if status == "Refunded":
			values["payment_status"] = "Refunded"
		frappe.db.set_value("Teleconsultation", refund.consult, values)


def submit_refund(refund):
	doc = frappe.get_doc("Consultation Refund", refund, for_update=True)
	if doc.status != "Pending" or doc.paystack_refund_id:
		return
	reference = frappe.db.get_value("Consultation Payment", doc.payment, "reference")
	try:
		data = paystack.create_refund(reference, doc.amount_kobo)
	except paystack.PaystackError as e:
		doc.status, doc.note = "Failed", str(e)
		doc.save(ignore_permissions=True)
		_set_consult_refund_status(doc, "Failed")
		return
	doc.paystack_refund_id = str(data.get("id") or "")
	doc.save(ignore_permissions=True)
	_set_consult_refund_status(doc, "Processing")


def submit_pending_refunds():
	for name in frappe.get_all(
		"Consultation Refund",
		filters={"status": "Pending", "paystack_refund_id": ["is", "not set"]},
		pluck="name",
	):
		submit_refund(name)


def apply_refund_event(event, data):
	refund_id = str(data.get("id") or "")
	name = (
		frappe.db.get_value("Consultation Refund", {"paystack_refund_id": refund_id}) if refund_id else None
	)
	if not name and data.get("transaction_reference"):
		name = frappe.db.get_value(
			"Consultation Refund", {"payment": data["transaction_reference"], "status": "Pending"}
		)
	if not name:
		frappe.log_error(title=f"Paystack {event} for unknown refund", message=frappe.as_json(data))
		return

	refund = frappe.get_doc("Consultation Refund", name, for_update=True)
	if refund.status != "Pending":
		return
	if event == "refund.processed":
		refund.update({"status": "Processed", "processed_on": now_datetime()})
		refund.save(ignore_permissions=True)
		frappe.db.set_value("Consultation Payment", refund.payment, "status", "Refunded")
		_set_consult_refund_status(refund, "Refunded")
	else:
		refund.update({"status": "Failed", "note": data.get("message") or "Paystack reported refund failure"})
		refund.save(ignore_permissions=True)
		_set_consult_refund_status(refund, "Failed")
		frappe.log_error(title=f"Refund {name} failed", message=frappe.as_json(data))


# ---------- safety nets ----------
def settle_before_expiry(consult):
	"""Before expiring a hold, ask Paystack whether its payment actually went through."""
	reference = frappe.db.get_value("Consultation Payment", {"consult": consult, "status": "Initialized"})
	if not reference:
		return False
	try:
		apply_verified_payment(paystack.verify_transaction(reference))
	except paystack.PaystackError:
		return False
	return frappe.db.get_value("Teleconsultation", consult, "status") != "Pending Payment"


def reconcile_recent():
	if not frappe.db.get_single_value("Paystack Settings", "enabled"):
		return
	for tx in paystack.list_transactions(f"{add_days(today(), -2)}T00:00:00", f"{today()}T23:59:59"):
		reference = tx.get("reference")
		if frappe.db.get_value("Consultation Payment", reference, "status") == "Initialized":
			apply_verified_payment(paystack.verify_transaction(reference))
