import frappe
from frappe import _
from frappe.utils import today

from sjayp_vet import booking, consultations, meet, no_shows, notifications, payments, payouts, strikes


def every_five_minutes():
	booking.expire_holds()
	payments.submit_pending_refunds()
	meet.retry_missing_meet_links()


def send_notifications():
	notifications.send_confirmations()
	notifications.send_reminders()


def watch_attendance():
	no_shows.flag_overdue()
	strikes.record_vet_cancellations()


def hourly():
	consultations.close_finished()


def payouts_hourly():
	payouts.mark_due()
	payouts.check_open()


def weekly_payouts():
	payouts.run_weekly()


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
