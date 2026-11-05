"""Emails and SMS: booking confirmation, reminders, no-show and suspension notices (A15)."""

from datetime import timedelta

import frappe
from frappe import _
from frappe.utils import (
	format_datetime,
	get_datetime,
	get_url,
	get_url_to_form,
	get_url_to_list,
	now_datetime,
)

TC = "Teleconsultation"
TEMPLATE = "sjv_notice"
WHEN = "EEE d MMM, h:mm a"
DAY_BEFORE = timedelta(hours=24)
# Skip the day-before email when the start is this close; the starting-soon reminder covers it.
DAY_BEFORE_MIN_LEAD = timedelta(hours=2)
# The job runs every 5 minutes, so this reminder goes out 30 to 35 minutes before the start.
STARTING_SOON = timedelta(minutes=35)
STAFF_ROLE = "Vet Verifier"


# ---------- delivery ----------
def send_email(recipients, subject, doc=None, heading=None, lines=(), cta_label=None, cta_url=None):
	recipients = [r for r in recipients if r]
	if not recipients:
		return
	try:
		frappe.sendmail(
			recipients=recipients,
			subject=subject,
			template=TEMPLATE,
			args={
				"heading": heading or subject,
				"lines": list(lines),
				"cta_label": cta_label,
				"cta_url": cta_url,
			},
			reference_doctype=TC if doc else None,
			reference_name=doc.name if doc else None,
		)
	except Exception:
		frappe.log_error(title=f"Sjayp Vet email failed: {subject}")


def queue_sms(doc=None, phone=None, message=None):
	if not phone or not message:
		return
	frappe.enqueue(
		"sjayp_vet.integrations.termii.send_sms_job",
		queue="short",
		to=phone,
		message=message,
		enqueue_after_commit=True,
	)


def staff_emails():
	users = frappe.get_all("Has Role", filters={"role": STAFF_ROLE, "parenttype": "User"}, pluck="parent")
	if not users:
		return []
	return frappe.get_all("User", filters={"name": ["in", users], "enabled": 1}, pluck="name")


def details(doc):
	owner = frappe.db.get_value("Pet Owner", doc.pet_owner, ["user", "full_name", "phone"], as_dict=True)
	vet = frappe.db.get_value("Veterinarian", doc.vet, ["user", "full_name"], as_dict=True)
	return frappe._dict(
		owner_email=owner.user,
		owner_name=owner.full_name,
		owner_phone=owner.phone,
		vet_email=vet.user,
		vet_name=vet.full_name,
		pet_name=frappe.db.get_value("Pet", doc.pet, "pet_name") if doc.pet else None,
		when=format_datetime(doc.scheduled_start, WHEN),
		time=format_datetime(doc.scheduled_start, "h:mm a"),
		portal_url=get_url("/vet/consults"),
		short_url=get_url("/vet"),
		desk_url=get_url_to_form(TC, doc.name),
	)


def _safely(fn, doc):
	try:
		fn(doc)
	except Exception:
		frappe.log_error(title=f"Sjayp Vet notification failed: {doc.name}")


def _claim(name, flag):
	"""Lock the consult and set the flag; returns the doc only for the caller that set it."""
	row = frappe.db.get_value(TC, name, ["status", flag], as_dict=True, for_update=True)
	if not row or row.status != "Confirmed" or row.get(flag):
		return None
	frappe.db.set_value(TC, name, flag, 1, update_modified=False)
	return frappe.get_doc(TC, name)


def _due(flag, ahead):
	now = now_datetime()
	return frappe.get_all(
		TC,
		filters=[
			["status", "=", "Confirmed"],
			[flag, "=", 0],
			["scheduled_start", ">", now],
			["scheduled_start", "<=", now + ahead],
		],
		pluck="name",
	)


# ---------- scheduled sweeps ----------
def send_confirmations():
	sent = []
	for name in frappe.get_all(TC, filters={"status": "Confirmed", "confirmation_sent": 0}, pluck="name"):
		doc = _claim(name, "confirmation_sent")
		if doc:
			_safely(booking_confirmed, doc)
			sent.append(name)
	return sent


def send_reminders():
	now = now_datetime()
	for name in _due("reminder_24h_sent", DAY_BEFORE):
		doc = _claim(name, "reminder_24h_sent")
		if not doc:
			continue
		start = get_datetime(doc.scheduled_start)
		booked_early = get_datetime(doc.creation) <= start - DAY_BEFORE
		if booked_early and start - now > DAY_BEFORE_MIN_LEAD:
			_safely(day_before, doc)

	for name in _due("reminder_30m_sent", STARTING_SOON):
		doc = _claim(name, "reminder_30m_sent")
		if doc:
			_safely(starting_soon, doc)


# ---------- messages ----------
def booking_confirmed(doc):
	d = details(doc)
	send_email(
		[d.owner_email],
		_("Consultation confirmed: {0}").format(d.when),
		doc=doc,
		heading=_("You're booked in"),
		lines=[
			_("{0} will see {1} on {2}.").format(d.vet_name, d.pet_name or _("you"), d.when),
			_(
				"Join from My consults from 10 minutes before the start. You'll also get a Google Calendar invitation."
			),
			_("If your animal gets worse before then, take it to the nearest clinic."),
		],
		cta_label=_("Open My consults"),
		cta_url=d.portal_url,
	)
	lines = [_("{0} booked a {1} on {2}.").format(d.owner_name, doc.consultation_type, d.when)]
	if doc.get("chief_complaint"):
		lines.append(_("Reason: {0}").format(doc.chief_complaint))
	send_email(
		[d.vet_email],
		_("New booking: {0}").format(d.when),
		doc=doc,
		heading=_("New booking"),
		lines=lines,
		cta_label=_("Open in Desk"),
		cta_url=d.desk_url,
	)
	queue_sms(
		doc=doc,
		phone=d.owner_phone,
		message=_("Sjayp Vet: your consult with {0} is confirmed for {1}. Join at {2}").format(
			d.vet_name, d.when, d.short_url
		),
	)


def day_before(doc):
	d = details(doc)
	send_email(
		[d.owner_email],
		_("Reminder: consultation on {0}").format(d.when),
		doc=doc,
		heading=_("Your consultation is coming up"),
		lines=[
			_("{0} will see {1} on {2}.").format(d.vet_name, d.pet_name or _("you"), d.when),
			_("Have recent photos, any medicines and your notes ready. Use a quiet spot with good network."),
			_("Need to change the time? You can reschedule from My consults up to 1 hour before."),
		],
		cta_label=_("Open My consults"),
		cta_url=d.portal_url,
	)


def starting_soon(doc):
	d = details(doc)
	send_email(
		[d.owner_email],
		_("Starting at {0}: your consultation").format(d.time),
		doc=doc,
		heading=_("Starting soon"),
		lines=[
			_("Your consultation with {0} starts at {1}.").format(d.vet_name, d.time),
			_("Join from My consults from 10 minutes before the start."),
		],
		cta_label=_("Join from My consults"),
		cta_url=d.portal_url,
	)
	send_email(
		[d.vet_email],
		_("Starting at {0}: {1}").format(d.time, d.owner_name),
		doc=doc,
		heading=_("Starting soon"),
		lines=[_("Your {0} with {1} starts at {2}.").format(doc.consultation_type, d.owner_name, d.time)],
		cta_label=_("Open in Desk"),
		cta_url=d.desk_url,
	)
	queue_sms(
		doc=doc,
		phone=d.owner_phone,
		message=_("Sjayp Vet: your consult with {0} starts at {1}. Join at {2}").format(
			d.vet_name, d.time, d.short_url
		),
	)


def no_show_review(names):
	send_email(
		staff_emails(),
		_("{0} consultation(s) need a no-show decision").format(len(names)),
		heading=_("No-show review"),
		lines=[_("These calls did not start on time: {0}").format(", ".join(names))],
		cta_label=_("Open the review queue"),
		cta_url=get_url_to_list(TC) + "?status=No-Show%20Review",
	)


def no_show_outcome(doc):
	d = details(doc)
	if doc.status == "Owner No-Show":
		send_email(
			[d.owner_email],
			_("Missed consultation on {0}").format(d.when),
			doc=doc,
			lines=[
				_("The call records show you didn't join your consultation with {0}.").format(d.vet_name),
				_(
					"The vet kept the slot for you, so this booking isn't refunded. You can book again any time."
				),
			],
			cta_label=_("Find a vet"),
			cta_url=d.short_url,
		)
	elif doc.status == "Vet No-Show":
		send_email(
			[d.owner_email],
			_("Sorry, your vet missed the consultation"),
			doc=doc,
			lines=[
				_("{0} didn't join your consultation on {1}. We're sorry.").format(d.vet_name, d.when),
				_("We've started a full refund to your card. Banks usually take 5 to 10 working days."),
			],
			cta_label=_("Book another vet"),
			cta_url=d.short_url,
		)
		send_email(
			[d.vet_email],
			_("Missed consultation on {0}").format(d.when),
			doc=doc,
			lines=[
				_("Our records show you didn't join the consultation with {0}.").format(d.owner_name),
				_("The owner has been refunded and a strike has been added to your account."),
			],
			cta_label=_("Open in Desk"),
			cta_url=d.desk_url,
		)
	elif doc.status == "Awaiting Notes":
		send_email(
			[d.vet_email],
			_("Please complete {0}").format(doc.name),
			doc=doc,
			lines=[_("Support confirmed this consultation took place. Write the notes and complete it.")],
			cta_label=_("Open in Desk"),
			cta_url=d.desk_url,
		)


def vet_suspended(vet, limit, window):
	info = frappe.db.get_value("Veterinarian", vet, ["user", "full_name"], as_dict=True)
	upcoming = frappe.db.count(TC, {"vet": vet, "status": "Confirmed"})
	send_email(
		staff_emails(),
		_("Vet suspended automatically: {0}").format(info.full_name),
		heading=_("Vet suspended"),
		lines=[
			_("{0} reached {1} strikes in {2} days. New bookings are paused.").format(
				info.full_name, limit, window
			),
			_("They have {0} confirmed consultation(s) still booked. Review them.").format(upcoming),
		],
		cta_label=_("Open profile"),
		cta_url=get_url_to_form("Veterinarian", vet),
	)
	send_email(
		[info.user],
		_("Your Sjayp Vet bookings are paused"),
		lines=[
			_(
				"You have {0} strikes in the last {1} days, so new bookings are paused while we review your account."
			).format(limit, window),
			_("Your confirmed consultations still stand unless we contact you."),
		],
	)
