"""Vet strikes (A10): a vet cancellation or no-show adds one; reaching the limit in the window suspends the vet."""

import frappe
from frappe import _
from frappe.utils import add_days, cint, now_datetime

from sjayp_vet import booking, notifications

TC = "Teleconsultation"
DEFAULT_LIMIT = 3
DEFAULT_WINDOW_DAYS = 90
CANCEL_LOOKBACK_DAYS = 7


def limits():
	s = booking.settings()
	return (
		cint(s.get("strike_limit")) or DEFAULT_LIMIT,
		cint(s.get("strike_window_days")) or DEFAULT_WINDOW_DAYS,
	)


def active_strikes(vet):
	_limit, window = limits()
	return frappe.db.count("Vet Strike", {"vet": vet, "struck_on": [">=", add_days(now_datetime(), -window)]})


def add_strike(vet, consult, reason):
	"""At most one strike per consult. Suspension is checked in after_strike."""
	if consult and frappe.db.exists("Vet Strike", {"consult": consult}):
		return None
	strike = frappe.get_doc(
		{
			"doctype": "Vet Strike",
			"vet": vet,
			"consult": consult,
			"reason": reason,
			"struck_on": now_datetime(),
		}
	).insert(ignore_permissions=True)
	return strike.name


def after_strike(doc, method=None):
	limit, window = limits()
	if active_strikes(doc.vet) >= limit:
		suspend_for_strikes(doc.vet, limit, window)


def suspend_for_strikes(vet, limit, window):
	status = frappe.db.get_value("Veterinarian", vet, "verification_status", for_update=True)
	if status != "Approved":
		return False
	frappe.db.set_value("Veterinarian", vet, {"verification_status": "Suspended", "is_accepting_bookings": 0})
	frappe.get_doc("Veterinarian", vet).add_comment(
		"Info", _("Suspended automatically: {0} strikes in {1} days.").format(limit, window)
	)
	notifications.vet_suspended(vet, limit, window)
	return True


def record_vet_cancellations():
	"""Strike for every recent cancellation made by the vet (booking.cancel with role Vet)."""
	since = add_days(now_datetime(), -CANCEL_LOOKBACK_DAYS)
	rows = frappe.get_all(
		TC,
		filters=[["status", "=", "Cancelled"], ["modified", ">=", since]],
		fields=["name", "vet", "cancelled_by"],
	)
	added = []
	for row in rows:
		if row.cancelled_by not in ("Vet", frappe.db.get_value("Veterinarian", row.vet, "user")):
			continue
		if add_strike(row.vet, row.name, _("Cancelled a confirmed consultation.")):
			added.append(row.name)
	return added
