from unittest.mock import ANY, patch

import frappe
from frappe.tests import IntegrationTestCase
from frappe.utils import add_to_date, now_datetime

from sjayp_vet import no_shows, strikes
from sjayp_vet.api.no_show import decide as api_decide
from sjayp_vet.tests.factories import make_bookable_vet
from sjayp_vet.tests.test_notifications import confirmed_consult

TC = "Teleconsultation"


class TestNoShows(IntegrationTestCase):
	def setUp(self):
		patch("sjayp_vet.notifications.send_email").start()
		patch("sjayp_vet.notifications.queue_sms").start()
		self.addCleanup(patch.stopall)
		self.c = confirmed_consult(confirmation_sent=1)
		self.start = add_to_date(now_datetime(), minutes=-20)
		frappe.db.set_value(
			TC,
			self.c.name,
			{"scheduled_start": self.start, "scheduled_end": add_to_date(self.start, minutes=30)},
		)

	def tearDown(self):
		frappe.set_user("Administrator")

	def flag(self):
		self.assertIn(self.c.name, no_shows.flag_overdue())
		self.assertEqual(frappe.db.get_value(TC, self.c.name, "status"), "No-Show Review")

	def test_missed_start_goes_to_review(self):
		self.flag()

	def test_both_joined_waits_until_slot_ends(self):
		joined = add_to_date(self.start, minutes=1)
		frappe.db.set_value(TC, self.c.name, {"owner_joined_at": joined, "vet_joined_at": joined})
		self.assertNotIn(self.c.name, no_shows.flag_overdue())
		self.assertEqual(frappe.db.get_value(TC, self.c.name, "status"), "Confirmed")

	def test_owner_no_show_pays_the_vet(self):
		self.flag()
		with patch("sjayp_vet.payments.refund_consult", autospec=True) as refund:
			no_shows.decide(self.c.name, "Owner No-Show")
		refund.assert_not_called()
		row = frappe.db.get_value(TC, self.c.name, ["status", "payout_status"], as_dict=True)
		self.assertEqual((row.status, row.payout_status), ("Owner No-Show", "Due"))
		self.assertFalse(frappe.db.exists("Vet Strike", {"consult": self.c.name}))

	def test_vet_no_show_refunds_and_strikes(self):
		self.flag()
		with patch("sjayp_vet.payments.refund_consult", autospec=True) as refund:
			no_shows.decide(self.c.name, "Vet No-Show", "Vet never joined")
		refund.assert_called_once_with(self.c.name, ANY)
		row = frappe.db.get_value(TC, self.c.name, ["status", "payout_status"], as_dict=True)
		self.assertEqual((row.status, row.payout_status), ("Vet No-Show", "Withheld"))
		self.assertTrue(frappe.db.exists("Vet Strike", {"consult": self.c.name, "vet": self.c.vet.name}))

	def test_consult_happened_returns_to_notes(self):
		self.flag()
		no_shows.decide(self.c.name, "Consult Happened")
		self.assertEqual(frappe.db.get_value(TC, self.c.name, "status"), "Awaiting Notes")

	def test_only_staff_decide(self):
		self.flag()
		frappe.set_user(self.c.owner.user)
		with self.assertRaises(frappe.PermissionError):
			api_decide(self.c.name, "Vet No-Show")


class TestStrikes(IntegrationTestCase):
	def setUp(self):
		patch("sjayp_vet.notifications.send_email").start()
		self.addCleanup(patch.stopall)
		self.vet = make_bookable_vet()

	def status(self):
		return frappe.db.get_value(
			"Veterinarian", self.vet.name, ["verification_status", "is_accepting_bookings"], as_dict=True
		)

	def test_three_strikes_suspend_the_vet(self):
		for _ in range(3):
			strikes.add_strike(self.vet.name, None, "test")
		row = self.status()
		self.assertEqual((row.verification_status, row.is_accepting_bookings), ("Suspended", 0))

	def test_old_strikes_do_not_count(self):
		strikes.add_strike(self.vet.name, None, "old")
		strikes.add_strike(self.vet.name, None, "old")
		frappe.db.set_value(
			"Vet Strike", {"vet": self.vet.name}, "struck_on", add_to_date(now_datetime(), days=-100)
		)
		strikes.add_strike(self.vet.name, None, "new")
		self.assertEqual(self.status().verification_status, "Approved")

	def test_vet_cancellation_adds_one_strike(self):
		c = confirmed_consult(vet=self.vet)
		frappe.db.set_value(TC, c.name, {"status": "Cancelled", "cancelled_by_role": "Vet"})
		self.assertIn(c.name, strikes.record_vet_cancellations())
		self.assertNotIn(c.name, strikes.record_vet_cancellations())
		self.assertEqual(frappe.db.count("Vet Strike", {"consult": c.name}), 1)

	def test_owner_cancellation_adds_no_strike(self):
		c = confirmed_consult(vet=self.vet)
		frappe.db.set_value(TC, c.name, {"status": "Cancelled", "cancelled_by_role": "Owner"})
		strikes.record_vet_cancellations()
		self.assertFalse(frappe.db.exists("Vet Strike", {"consult": c.name}))
