"""Weekly vet payouts (A5).

Each week, Due consults are summed per vet into a Draft Vet Payout. Nothing is sent until a
Verifier approves it; approval sends one Paystack Transfer per payout. A transfer is identified
by its reference, so before treating a failed or timed-out request as "not sent" we always ask
Paystack about that reference. Consults go Due -> Processing -> Paid, or back to Due when a
payout fails or is discarded.
"""

from datetime import timedelta
from urllib.parse import quote

import frappe
import requests
from frappe import _
from frappe.utils import (
	add_to_date,
	cint,
	flt,
	fmt_money,
	get_url_to_form,
	get_url_to_list,
	getdate,
	now_datetime,
	today,
)

from sjayp_vet import booking, notifications
from sjayp_vet.integrations import paystack

TC = "Teleconsultation"
PAYOUT = "Vet Payout"
DEFAULT_DELAY_HOURS = 72
DEFAULT_WEEKDAY = "Monday"
IN_FLIGHT = ("Approved", "Queued")
FINAL_FAILURES = ("failed", "reversed", "abandoned", "blocked", "rejected")
NO_REFUND = ("", "Not Applicable")
RETRY_AFTER_MINUTES = 30
MAX_REASON = 500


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


def _items(doc):
	return [i.consult for i in doc.items]


# ---------- weekly drafts ----------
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
	created = [name for name in (create_payout(vet) for vet in vets) if name]
	if created:
		_notify_drafts(created)
	return created


def create_payout(vet):
	"""A Draft payout for the vet's Due consults. Nothing is sent until it is approved."""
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
			"doctype": PAYOUT,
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
	return payout.name


# ---------- approval ----------
def approve(payout):
	doc = frappe.get_doc(PAYOUT, payout, for_update=True)
	if doc.status != "Draft":
		frappe.throw(_("Only a Draft payout can be approved."))
	info = payable_vet(doc.vet)
	if not info or info.paystack_recipient_code != doc.recipient_code:
		frappe.throw(
			_(
				"This vet can't be paid right now: the account isn't approved or the bank details changed. "
				"Discard this payout; its consultations will return to Due."
			)
		)
	doc.update({"status": "Approved", "approved_by": frappe.session.user, "approved_on": now_datetime()})
	doc.save(ignore_permissions=True)
	frappe.enqueue(
		"sjayp_vet.payouts.submit_transfer", payout=doc.name, queue="short", enqueue_after_commit=True
	)
	return doc.status


def approve_all():
	results = {}
	for name in frappe.get_all(PAYOUT, filters={"status": "Draft"}, pluck="name"):
		try:
			results[name] = approve(name)
		except frappe.ValidationError as e:
			results[name] = str(e)
	return results


def discard(payout, reason):
	reason = (reason or "").strip()
	if not reason:
		frappe.throw(_("Give a reason for discarding this payout."))
	if len(reason) > MAX_REASON:
		frappe.throw(_("Reasons can be up to {0} characters.").format(MAX_REASON))
	doc = frappe.get_doc(PAYOUT, payout, for_update=True)
	if doc.status != "Draft":
		frappe.throw(_("Only a Draft payout can be discarded."))
	doc.update({"status": "Cancelled", "failure_reason": reason})
	doc.save(ignore_permissions=True)
	_set_consults(_items(doc), "Due", only_from="Processing")
	doc.add_comment("Info", _("Discarded by {0}: {1}").format(frappe.session.user, reason))
	return doc.status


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
	doc = frappe.get_doc(PAYOUT, payout, for_update=True)
	if doc.status != "Approved":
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
	doc = frappe.get_doc(PAYOUT, payout, for_update=True)
	if doc.status not in IN_FLIGHT:
		return doc.status
	try:
		data = _lookup(doc.transfer_reference)
	except requests.RequestException:
		return doc.status
	if data:
		return _apply(doc, data)
	if doc.status == "Approved":
		return submit_transfer(doc.name)  # approved but never reached Paystack, so send it now
	return doc.status


def check_open():
	"""Hourly: settle Queued transfers and retry Approved ones that never reached Paystack."""
	cutoff = add_to_date(now_datetime(), minutes=-RETRY_AFTER_MINUTES)
	names = frappe.get_all(
		PAYOUT,
		filters={"status": ["in", list(IN_FLIGHT)]},
		or_filters=[["status", "=", "Queued"], ["approved_on", "<", cutoff]],
		pluck="name",
	)
	return {name: refresh(name) for name in names}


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
				"Paystack is waiting for an OTP. Finalize this transfer in the Paystack dashboard."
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
		cta_url=get_url_to_form(PAYOUT, doc.name),
	)
	return doc.status


# ---------- emails ----------
def _notify_drafts(names):
	total = sum(flt(frappe.db.get_value(PAYOUT, name, "total")) for name in names)
	notifications.send_email(
		notifications.staff_emails(),
		_("{0} vet payout(s) waiting for approval").format(len(names)),
		heading=_("Payouts to approve"),
		lines=[
			_("This week's payouts total {0}.").format(fmt_money(total, currency="NGN")),
			_("Review them, then approve to send the transfers. Nothing is sent before approval."),
		],
		cta_label=_("Review payouts"),
		cta_url=get_url_to_list(PAYOUT) + "?status=Draft",
	)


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
		cta_url=get_url_to_form(PAYOUT, doc.name),
	)
