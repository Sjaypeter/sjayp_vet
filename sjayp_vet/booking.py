"""Slots, holds, cancellation and rescheduling.

Concurrency: every write that could double-book first locks the vet's row, so bookings
for one vet run one at a time. Conflict checks use FOR UPDATE reads, which see rows
committed by other transactions even under MariaDB's REPEATABLE READ snapshot.
"""

from datetime import datetime, timedelta

import frappe
from frappe import _
from frappe.utils import add_to_date, cint, flt, get_datetime, get_time, getdate, now_datetime

from sjayp_vet.constants import WEEKDAYS

BLOCKING_STATUSES = ("Confirmed", "In Progress", "Awaiting Notes")


class SlotUnavailable(frappe.ValidationError):
	pass


def settings():
	return frappe.get_cached_doc("Telemedicine Settings")


def _blocking(tc):
	return tc.status.isin(BLOCKING_STATUSES) | (
		(tc.status == "Pending Payment") & (tc.hold_expires_at > now_datetime())
	)


def busy_intervals(vet, start, end, exclude=None, for_update=False):
	tc = frappe.qb.DocType("Teleconsultation")
	query = (
		frappe.qb.from_(tc)
		.select(tc.scheduled_start, tc.scheduled_end)
		.where(tc.vet == vet)
		.where(tc.scheduled_start < end)
		.where(tc.scheduled_end > start)
		.where(_blocking(tc))
	)
	if exclude:
		query = query.where(tc.name != exclude)
	if for_update:
		query = query.for_update()
	intervals = [(get_datetime(s), get_datetime(e)) for s, e in query.run()]

	off = frappe.qb.DocType("Vet Time Off")
	time_off = (
		frappe.qb.from_(off)
		.select(off.from_datetime, off.to_datetime)
		.where(off.vet == vet)
		.where(off.from_datetime < end)
		.where(off.to_datetime > start)
	)
	return intervals + [(get_datetime(s), get_datetime(e)) for s, e in time_off.run()]


def owner_has_conflict(owner, start, end, exclude=None):
	tc = frappe.qb.DocType("Teleconsultation")
	query = (
		frappe.qb.from_(tc)
		.select(tc.name)
		.where(tc.pet_owner == owner)
		.where(tc.scheduled_start < end)
		.where(tc.scheduled_end > start)
		.where(_blocking(tc))
		.for_update()
	)
	if exclude:
		query = query.where(tc.name != exclude)
	return bool(query.run())


def active_hold_count(owner):
	return frappe.db.count(
		"Teleconsultation",
		{"pet_owner": owner, "status": "Pending Payment", "hold_expires_at": [">", now_datetime()]},
	)


def vet_fee(vet_doc, consultation_type):
	for row in vet_doc.fees:
		if row.consultation_type == consultation_type:
			return flt(row.fee)
	frappe.throw(_("This vet doesn't offer {0}.").format(consultation_type), SlotUnavailable)


def generate_slots(vet_doc, consultation_type, date, exclude=None):
	"""Free (start, end) datetimes for one day, inside the lead-time and horizon window."""
	ctype = frappe.get_cached_doc("Consultation Type", consultation_type)
	if not ctype.is_active:
		frappe.throw(_("{0} is not available right now.").format(consultation_type), SlotUnavailable)
	vet_fee(vet_doc, consultation_type)

	cfg = settings()
	date = getdate(date)
	now = now_datetime()
	earliest = add_to_date(now, minutes=cint(cfg.booking_lead_minutes))
	latest = add_to_date(now, days=cint(cfg.booking_horizon_days))
	duration = timedelta(minutes=cint(ctype.duration_minutes))
	day_start = datetime.combine(date, datetime.min.time())
	busy = busy_intervals(vet_doc.name, day_start, day_start + timedelta(days=1), exclude=exclude)

	slots = []
	for row in vet_doc.availability:
		if row.weekday != WEEKDAYS[date.weekday()]:
			continue
		cursor = datetime.combine(date, get_time(row.start_time))
		window_end = datetime.combine(date, get_time(row.end_time))
		while cursor + duration <= window_end:
			end = cursor + duration
			if earliest <= cursor <= latest and not any(s < end and e > cursor for s, e in busy):
				slots.append((cursor, end))
			cursor = end
	return sorted(slots)


def bookable_vet(vet):
	doc = frappe.get_doc("Veterinarian", vet)
	if not (doc.is_accepting_bookings and doc.can_accept_bookings()):
		frappe.throw(_("This vet is not taking bookings right now."), SlotUnavailable)
	return doc


def _validate_subjects(owner, vet_doc, ctype, pet, parent_consult):
	if ctype.requires_pet:
		if not pet:
			frappe.throw(_("Choose which pet this consultation is for."))
		pet_doc = frappe.get_doc("Pet", pet)
		if pet_doc.pet_owner != owner or not pet_doc.is_active:
			frappe.throw(_("Choose one of your own pets."))
		treated = {row.species for row in vet_doc.species_treated}
		if treated and pet_doc.species not in treated:
			frappe.throw(_("This vet doesn't treat {0}.").format(pet_doc.species))
	else:
		pet = None

	if ctype.requires_parent_consult:
		parent = (
			frappe.db.get_value(
				"Teleconsultation", parent_consult, ["pet_owner", "vet", "status"], as_dict=True
			)
			if parent_consult
			else None
		)
		if (
			not parent
			or parent.pet_owner != owner
			or parent.vet != vet_doc.name
			or parent.status not in ("Completed", "Closed")
		):
			frappe.throw(_("A follow-up must follow one of your completed consultations with this vet."))
	else:
		parent_consult = None
	return pet, parent_consult


def create_hold(
	owner,
	vet,
	consultation_type,
	scheduled_start,
	pet=None,
	parent_consult=None,
	chief_complaint=None,
	symptom_duration=None,
):
	start = get_datetime(scheduled_start)
	ctype = frappe.get_cached_doc("Consultation Type", consultation_type)

	frappe.db.get_value("Veterinarian", vet, "name", for_update=True)  # serialise bookings per vet
	vet_doc = bookable_vet(vet)
	fee = vet_fee(vet_doc, consultation_type)
	pet, parent_consult = _validate_subjects(owner, vet_doc, ctype, pet, parent_consult)

	offered = {s for s, _end in generate_slots(vet_doc, consultation_type, start.date())}
	end = start + timedelta(minutes=cint(ctype.duration_minutes))
	if start not in offered or busy_intervals(vet, start, end, for_update=True):
		frappe.throw(_("That time is no longer available. Pick another slot."), SlotUnavailable)
	if owner_has_conflict(owner, start, end):
		frappe.throw(_("You already have a consultation at that time."), SlotUnavailable)

	cfg = settings()
	if active_hold_count(owner) >= cint(cfg.max_active_holds):
		frappe.throw(_("Finish paying for your pending booking before starting another."))

	platform_fee = flt(fee * flt(cfg.commission_percent) / 100, 0)
	return frappe.get_doc(
		{
			"doctype": "Teleconsultation",
			"pet_owner": owner,
			"pet": pet,
			"vet": vet,
			"consultation_type": consultation_type,
			"parent_consult": parent_consult,
			"scheduled_start": start,
			"scheduled_end": end,
			"hold_expires_at": add_to_date(now_datetime(), minutes=cint(cfg.hold_minutes)),
			"status": "Pending Payment",
			"payment_status": "Unpaid",
			"fee": fee,
			"platform_fee": platform_fee,
			"vet_share": fee - platform_fee,
			"chief_complaint": chief_complaint,
			"symptom_duration": symptom_duration,
		}
	).insert(ignore_permissions=True)


def cancel(consult, role, reason=None):
	"""role: Owner, Vet or Support. Returns whether the payment will be refunded."""
	doc = frappe.get_doc("Teleconsultation", consult, for_update=True)
	if doc.status == "Pending Payment":
		refund = False
	elif doc.status == "Confirmed":
		refund = role != "Owner" or doc.hours_until_start() >= cint(settings().refund_cutoff_hours)
	else:
		frappe.throw(_("A {0} consultation can't be cancelled.").format(doc.status))

	doc.update(
		{
			"status": "Cancelled",
			"cancelled_on": now_datetime(),
			"cancelled_by": frappe.session.user,
			"cancelled_by_role": role,
			"cancel_reason": reason,
		}
	)
	if doc.payment_status == "Paid":
		doc.refund_status = "Due" if refund else "Not Applicable"
		doc.payout_status = "Withheld" if refund else "Due"
	doc.save(ignore_permissions=True)
	if doc.calendar_event_id:
		frappe.enqueue(
			"sjayp_vet.meet.delete_meet", consult=doc.name, queue="short", enqueue_after_commit=True
		)
	if refund and doc.payment_status == "Paid":
		from sjayp_vet import payments  # local import: payments imports booking

		payments.refund_consult(doc.name, reason or _("Cancelled by {0}").format(role))
	return {"status": doc.status, "refund": refund}


def reschedule(consult, new_start):
	doc = frappe.get_doc("Teleconsultation", consult, for_update=True)
	if doc.status != "Confirmed":
		frappe.throw(_("Only confirmed consultations can be rescheduled."))

	cfg = settings()
	hours = doc.hours_until_start()
	if hours < cint(cfg.reschedule_cutoff_hours):
		frappe.throw(_("It's too late to reschedule this consultation."))
	late = hours < cint(cfg.refund_cutoff_hours)
	if late and cint(doc.reschedule_count) >= cint(cfg.max_free_reschedules):
		frappe.throw(_("You've already used your free late reschedule."))

	frappe.db.get_value("Veterinarian", doc.vet, "name", for_update=True)
	vet_doc = frappe.get_doc("Veterinarian", doc.vet)
	start = get_datetime(new_start)
	duration = cint(frappe.get_cached_value("Consultation Type", doc.consultation_type, "duration_minutes"))
	end = start + timedelta(minutes=duration)

	offered = {
		s for s, _end in generate_slots(vet_doc, doc.consultation_type, start.date(), exclude=doc.name)
	}
	if start not in offered or busy_intervals(doc.vet, start, end, exclude=doc.name, for_update=True):
		frappe.throw(_("That time is no longer available. Pick another slot."), SlotUnavailable)
	if owner_has_conflict(doc.pet_owner, start, end, exclude=doc.name):
		frappe.throw(_("You already have a consultation at that time."), SlotUnavailable)

	doc.scheduled_start, doc.scheduled_end = start, end
	if late:
		doc.reschedule_count = cint(doc.reschedule_count) + 1
	doc.save(ignore_permissions=True)
	frappe.enqueue("sjayp_vet.meet.move_meet", consult=doc.name, queue="short", enqueue_after_commit=True)
	return {"scheduled_start": str(start), "scheduled_end": str(end)}


def expire_holds():
	from sjayp_vet import payments  # local import: payments imports booking

	tc = frappe.qb.DocType("Teleconsultation")
	names = (
		frappe.qb.from_(tc)
		.select(tc.name)
		.where(tc.status == "Pending Payment")
		.where(tc.hold_expires_at <= now_datetime())
		.run(pluck=True)
	)
	expired = []
	for name in names:
		if payments.settle_before_expiry(name):
			continue  # it was actually paid
		doc = frappe.get_doc("Teleconsultation", name, for_update=True)
		if doc.status == "Pending Payment":
			frappe.db.set_value("Teleconsultation", name, "status", "Expired")
			expired.append(name)
	return expired
