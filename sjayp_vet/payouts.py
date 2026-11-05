"""Weekly vet payouts (A5): Due consults are summed per vet and sent as one Paystack Transfer.

A transfer is identified by its reference, so before treating a failed or timed-out request
as "not sent" we always ask Paystack about that reference. Consults go Due -> Processing ->
Paid, or back to Due if the transfer fails.
"""

from datetime import timedelta
from urllib.parse import quote

import frappe
import requests
from frappe import _
from frappe.utils import add_to_date, cint, flt, fmt_money, get_url_to_form, getdate, now_datetime, today

from sjayp_vet import booking, notifications
from sjayp_vet.integrations import paystack

TC = "Teleconsultation"
DEFAULT_DELAY_HOURS = 72
DEFAULT_WEEKDAY = "Monday"
OPEN = ("Draft", "Queued")
FINAL_FAILURES = ("failed", "reversed", "abandoned", "blocked", "rejected")
NO_REFUND = ("", "Not Applicable")
DRAFT_GRACE_MINUTES = 30


def settings():
	s = booking.settings()
	return frappe._dict(
		delay=timedelta(hours=cint(s.get("payout_delay_hours")) or DEFAULT_DELAY_HOURS),
		weekday=s.get("payout_weekday") or DEFAULT_WEEKDAY,
	)


# ---------- Due ----------
def mark_due():
	"""Completed, paid, unrefunded consults become Due once the dispute window has passed."""
	tc = frappe.qb.DocType(TC)
	cutoff = now_datetime() - settings().delay
	names = (
		frappe.qb.from_(tc)
		.select(tc.name)
		.where(tc.status.isin(["Completed", "Closed"]))
		.where(tc.payment_status == "Paid")
		.where(tc.completed_on <= cutoff)
		.where(tc.payout_status.isnull() | tc.payout_status.isin(["", "Not Due"]))
		.where(tc.refund_status.isnull() | tc.refund_status.isin(list(NO_REFUND)))
	).run(pluck=True)
	if names:
		frappe.qb.update(tc).set(tc.payout_status, "Due").where(tc.name.isin(names)).run()
	return names


def _set_consults(names, status, only_from):
	if not names:
		return
	tc = frappe.qb.DocType(TC)
	(
		frappe.qb.update(tc)
		.set(tc.payout_status, status)
		.where(tc.name.isin(names))
		.where(tc.payout_status == only_from)
	).run()


# ---------- weekly run ----------
def run_weekly():
	if getdate(today()).strftime("%A") != settings().weekday:
		return []
	return create_payouts()


def payable_vet(vet):
	info = frappe.db.get_value(
		"Veterinarian",
		vet,
		["full_name", "verification_status", "paystack_recipient_code", "bank_details_changed"],
		as_dict=True,
	)
	if (
		not info
		or info.verification_status != "Approved"
		or not info.paystack_recipient_code
		or info.bank_details_changed
	):
		return None
	return info


def create_payouts():
	mark_due()
	vets = frappe.get_all(TC, filters={"payout_status": "Due"}, pluck="vet", distinct=True)
	return [name for name in (create_payout(vet) for vet in vets) if name]


def create_payout(vet):
	frappe.db.get_value("Veterinarian", vet, "name", for_update=True)
	info = payable_vet(vet)
	if not info:
		return None
	rows = frappe.get_all(
		TC,
		filters={"vet": vet, "payout_status": "Due"},
		fields=["name", "vet_share", "completed_on", "scheduled_start"],
		order_by="scheduled_start asc",
	)
	rows = [r for r in rows if flt(r.vet_share) > 0]
	if not rows:
		return None

	payout = frappe.get_doc(
		{
			"doctype": "Vet Payout",
			"vet": vet,
			"vet_name": info.full_name,
			"status": "Draft",
			"recipient_code": info.paystack_recipient_code,
			"transfer_reference": f"sjv-payout-{frappe.generate_hash(length=16)}",
			"total": sum(flt(r.vet_share) for r in rows),
			"consult_count": len(rows),
			"period_start": min(getdate(r.completed_on or r.scheduled_start) for r in rows),
			"period_end": getdate(today()),
			"items": [
				{"consult": r.name, "vet_share": r.vet_share, "completed_on": r.completed_on} for r in rows
			],
		}
	).insert(ignore_permissions=True)
	_set_consults([r.name for r in rows], "Processing", only_from="Due")
	frappe.enqueue(
		"sjayp_vet.payouts.submit_transfer", payout=payout.name, queue="short", enqueue_after_commit=True
	)
	return payout.name


# ---------- Paystack ----------
def _lookup(reference):
	"""The transfer Paystack holds for this reference, or None if it has none.

	Network errors propagate: an unknown answer must never be read as "not sent".
	"""
	try:
		return paystack.request("GET", f"/transfer/verify/{quote(reference)}")
	except paystack.PaystackError:
		return None


def submit_transfer(payout):
	doc = frappe.get_doc("Vet Payout", payout, for_update=True)
	if doc.status != "Draft":
		return doc.status
	try:
		data = paystack.request(
			"POST",
			"/transfer",
			json={
				"source": "balance",
				"amount": paystack.to_kobo(doc.total),
				"recipient": doc.recipient_code,
				"reference": doc.transfer_reference,
				"currency": "NGN",
				"reason": _("Sjayp Vet payout {0}").format(doc.name),
			},
		)
	except requests.RequestException:
		return doc.status  # outcome unknown; check_open asks Paystack by reference before retrying
	except paystack.PaystackError as e:
		try:
			existing = _lookup(doc.transfer_reference)
		except requests.RequestException:
			return doc.status
		return _apply(doc, existing) if existing else _fail(doc, str(e))
	return _apply(doc, data)


def refresh(payout):
	doc = frappe.get_doc("Vet Payout", payout, for_update=True)
	if doc.status not in OPEN:
		return doc.status
	try:
		data = _lookup(doc.transfer_reference)
	except requests.RequestException:
		return doc.status
	if data:
		return _apply(doc, data)
	if doc.status == "Draft":
		return submit_transfer(doc.name)  # it never reached Paystack, so send it now
	return doc.status


def check_open():
	cutoff = add_to_date(now_datetime(), minutes=-DRAFT_GRACE_MINUTES)
	names = frappe.get_all(
		"Vet Payout",
		or_filters=[["status", "=", "Queued"], ["creation", "<", cutoff]],
		filters={"status": ["in", list(OPEN)]},
		pluck="name",
	)
	return {name: refresh(name) for name in names}


def _items(doc):
	return [i.consult for i in doc.items]


def _apply(doc, data):
	status = (data.get("status") or "").lower()
	doc.update({"transfer_code": data.get("transfer_code") or doc.transfer_code, "transfer_status": status})
	if status == "success":
		doc.update({"status": "Paid", "paid_on": now_datetime(), "failure_reason": None})
		doc.save(ignore_permissions=True)
		_set_consults(_items(doc), "Paid", only_from="Processing")
		_notify_paid(doc)
	elif status in FINAL_FAILURES:
		return _fail(doc, _("Paystack reported the transfer as {0}.").format(status))
	else:
		doc.status = "Queued"
		if status == "otp":
			doc.failure_reason = _(
				"Paystack is waiting for an OTP. Finalize it in the Paystack dashboard, or turn off OTP for transfers."
			)
		doc.save(ignore_permissions=True)
	return doc.status


def _fail(doc, reason):
	doc.update({"status": "Failed", "failure_reason": reason})
	doc.save(ignore_permissions=True)
	_set_consults(_items(doc), "Due", only_from="Processing")
	notifications.send_email(
		notifications.staff_emails(),
		_("Vet payout failed: {0}").format(doc.name),
		heading=_("Payout failed"),
		lines=[
			_("The payout of {0} to {1} failed: {2}").format(
				fmt_money(doc.total, currency="NGN"), doc.vet_name, reason
			),
			_("Its consultations are Due again and will be included in the next run."),
		],
		cta_label=_("Open payout"),
		cta_url=get_url_to_form("Vet Payout", doc.name),
	)
	return doc.status


def _notify_paid(doc):
	notifications.send_email(
		[frappe.db.get_value("Veterinarian", doc.vet, "user")],
		_("Payout sent: {0}").format(fmt_money(doc.total, currency="NGN")),
		heading=_("Payout sent"),
		lines=[
			_("We've sent {0} for {1} consultation(s) to your bank account.").format(
				fmt_money(doc.total, currency="NGN"), doc.consult_count
			),
			_("Banks usually credit transfers within a few hours."),
		],
		cta_label=_("View payout"),
		cta_url=get_url_to_form("Vet Payout", doc.name),
	)
