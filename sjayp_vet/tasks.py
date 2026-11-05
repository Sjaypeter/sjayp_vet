import frappe
from frappe import _
from frappe.utils import today

from sjayp_vet import booking, consultations, meet, payments


def every_five_minutes():
	booking.expire_holds()
	payments.submit_pending_refunds()
	meet.retry_missing_meet_links()


def hourly():
	consultations.close_finished()


def daily():
	pause_vets_with_expired_licences()
	payments.reconcile_recent()


def pause_vets_with_expired_licences():
	expired = frappe.get_all(
		"Veterinarian",
		filters={
			"verification_status": "Approved",
			"is_accepting_bookings": 1,
			"licence_expiry": ["<", today()],
		},
		pluck="name",
	)
	for name in expired:
		frappe.db.set_value("Veterinarian", name, "is_accepting_bookings", 0)
		frappe.get_doc("Veterinarian", name).add_comment(
			"Info", _("Bookings paused automatically: licence expired.")
		)
