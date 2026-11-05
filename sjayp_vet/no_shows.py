"""Calls that never started: flag them for review, then apply the Verifier's decision (A9, A10)."""

from datetime import timedelta

import frappe
from frappe import _
from frappe.utils import cint, get_datetime, now_datetime

from sjayp_vet import booking, notifications, payments, strikes

TC = "Teleconsultation"
REVIEW = "No-Show Review"
DECISIONS = ("Owner No-Show", "Vet No-Show", "Consult Happened")
DEFAULT_GRACE_MINUTES = 15
MAX_NOTE = 500


def grace():
	return timedelta(minutes=cint(booking.settings().get("no_show_grace_minutes")) or DEFAULT_GRACE_MINUTES)


def flag_overdue():
	now, wait = now_datetime(), grace()
	rows = frappe.get_all(
		TC,
		filters=[["status", "=", "Confirmed"], ["scheduled_start", "<", now - wait]],
		fields=["name", "scheduled_end", "owner_joined_at", "vet_joined_at"],
	)
	flagged = []
	for row in rows:
		# Both joined but nobody pressed Start: they are probably talking, so wait for the slot to end.
		if row.owner_joined_at and row.vet_joined_at and now < get_datetime(row.scheduled_end) + wait:
			continue
		if frappe.db.get_value(TC, row.name, "status", for_update=True) != "Confirmed":
			continue
		frappe.db.set_value(TC, row.name, {"status": REVIEW, "no_show_flagged_on": now})
		frappe.get_doc(TC, row.name).add_comment(
			"Info", _("The call did not start on time. Sent for no-show review.")
		)
		flagged.append(row.name)
	if flagged:
		notifications.no_show_review(flagged)
	return flagged


def decide(consult, decision, note=None):
	if decision not in DECISIONS:
		frappe.throw(_("Choose one of: {0}").format(", ".join(DECISIONS)))
	note = (note or "").strip()
	if len(note) > MAX_NOTE:
		frappe.throw(_("Notes can be up to {0} characters.").format(MAX_NOTE))

	frappe.db.get_value(TC, consult, "name", for_update=True)
	doc = frappe.get_doc(TC, consult)
	if doc.status != REVIEW:
		frappe.throw(_("This consultation is not waiting for a no-show decision."))

	doc.update(
		{"no_show_decision": decision, "no_show_decided_by": frappe.session.user, "no_show_note": note}
	)
	if decision == "Owner No-Show":
		doc.update({"status": "Owner No-Show", "payout_status": "Due"})
	elif decision == "Vet No-Show":
		doc.update({"status": "Vet No-Show", "payout_status": "Withheld"})
	else:
		doc.update(
			{
				"status": "Awaiting Notes",
				"started_on": doc.started_on or doc.scheduled_start,
				"ended_on": doc.ended_on or doc.scheduled_end,
			}
		)
	doc.save(ignore_permissions=True)

	if decision == "Vet No-Show":
		if doc.payment_status == "Paid":
			payments.refund_consult(doc.name, _("The vet did not attend."))
		strikes.add_strike(doc.vet, doc.name, _("Did not attend the consultation."))

	notifications.no_show_outcome(doc)
	return doc.status
