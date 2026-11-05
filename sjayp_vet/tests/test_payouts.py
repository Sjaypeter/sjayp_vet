from unittest.mock import patch

import frappe
from frappe.tests import IntegrationTestCase
from frappe.utils import add_days, add_to_date, flt, now_datetime, today

from sjayp_vet import payouts
from sjayp_vet.api.payouts import approve as api_approve
from sjayp_vet.billing.report.platform_revenue.platform_revenue import execute as platform_revenue
from sjayp_vet.billing.report.vet_earnings.vet_earnings import execute as vet_earnings
from sjayp_vet.billing.report.vet_reliability.vet_reliability import execute as vet_reliability
from sjayp_vet.integrations import paystack
from sjayp_vet.tests.factories import make_bookable_vet
from sjayp_vet.tests.test_notifications import confirmed_consult

TC = "Teleconsultation"
WIDE = {"from_date": add_days(today(), -30), "to_date": add_days(today(), 60)}


def completed(vet=None, hours_ago=80, time="09:00:00", **values):
	c = confirmed_consult(vet=vet, time=time, confirmation_sent=1)
	frappe.db.set_value(
		TC,
		c.name,
		{
			"status": "Completed",
			"completed_on": add_to_date(now_datetime(), hours=-hours_ago),
			"payout_status": "Not Due",
			**values,
		},
	)
	return c


class FakePaystack:
	"""Stands in for paystack.request: POST /transfer and GET /transfer/verify/<ref>."""

	def __init__(self, create="pending", verify="success", reject=False):
		self.create, self.verify, self.reject = create, verify, reject
		self.posts = []

	def __call__(self, method, path, full=False, **kwargs):
		if method == "POST" and path == "/transfer":
			self.posts.append(kwargs["json"])
			if self.reject:
				raise paystack.PaystackError("Your balance is not enough to fulfil this request")
			return {"status": self.create, "transfer_code": "TRF_test"}
		if path.startswith("/transfer/verify/"):
			if self.verify is None:
				raise paystack.PaystackError("Transfer not found")
			return {"status": self.verify, "transfer_code": "TRF_test"}
		raise AssertionError(f"unexpected Paystack call {method} {path}")


class TestPayouts(IntegrationTestCase):
	def setUp(self):
		patch("sjayp_vet.notifications.send_email").start()
		self.addCleanup(patch.stopall)
		self.vet = make_bookable_vet()

	def tearDown(self):
		frappe.set_user("Administrator")

	def paystack(self, **kwargs):
		fake = FakePaystack(**kwargs)
		patch("sjayp_vet.integrations.paystack.request", new=fake).start()
		return fake

	def payout_status(self, consult):
		return frappe.db.get_value(TC, consult, "payout_status")

	def make_payout(self, count=1, approved=True):
		consults = [completed(vet=self.vet, time=t) for t in ("09:00:00", "10:00:00")[:count]]
		payouts.mark_due()
		name = payouts.create_payout(self.vet.name)
		self.assertTrue(name)
		if approved:
			payouts.approve(name)
		return name, consults

	def test_due_only_after_dispute_window(self):
		old = completed(vet=self.vet, hours_ago=80)
		recent = completed(vet=self.vet, hours_ago=10, time="10:00:00")
		payouts.mark_due()
		self.assertEqual(self.payout_status(old.name), "Due")
		self.assertEqual(self.payout_status(recent.name), "Not Due")

	def test_refunded_consults_never_become_due(self):
		c = completed(vet=self.vet, refund_status="Processing")
		payouts.mark_due()
		self.assertEqual(self.payout_status(c.name), "Not Due")

	def test_one_payout_per_vet_and_no_double_counting(self):
		name, consults = self.make_payout(count=2, approved=False)
		payout = frappe.get_doc("Vet Payout", name)
		expected = sum(flt(frappe.db.get_value(TC, c.name, "vet_share")) for c in consults)
		self.assertEqual((payout.status, payout.consult_count, flt(payout.total)), ("Draft", 2, expected))
		self.assertEqual({self.payout_status(c.name) for c in consults}, {"Processing"})
		self.assertIsNone(payouts.create_payout(self.vet.name))

	def test_nothing_is_sent_without_approval(self):
		name, _consults = self.make_payout(approved=False)
		fake = self.paystack(create="success")
		self.assertEqual(payouts.submit_transfer(name), "Draft")
		self.assertEqual(payouts.refresh(name), "Draft")
		self.assertNotIn(name, payouts.check_open())
		self.assertEqual(fake.posts, [])

	def test_approval_rechecks_the_vets_bank_details(self):
		name, _consults = self.make_payout(approved=False)
		frappe.db.set_value("Veterinarian", self.vet.name, "bank_details_changed", 1)
		with self.assertRaises(frappe.ValidationError):
			payouts.approve(name)

	def test_only_staff_can_approve(self):
		name, _consults = self.make_payout(approved=False)
		frappe.set_user(self.vet.user)
		with self.assertRaises(frappe.PermissionError):
			api_approve(name)

	def test_discard_returns_consults_to_due(self):
		name, consults = self.make_payout(approved=False)
		self.assertEqual(payouts.discard(name, "Bank account under review"), "Cancelled")
		self.assertEqual(self.payout_status(consults[0].name), "Due")

	def test_immediate_success_marks_everything_paid(self):
		name, consults = self.make_payout()
		fake = self.paystack(create="success")
		self.assertEqual(payouts.submit_transfer(name), "Paid")
		payout = frappe.get_doc("Vet Payout", name)
		self.assertEqual(fake.posts[0]["amount"], paystack.to_kobo(payout.total))
		self.assertEqual(fake.posts[0]["recipient"], payout.recipient_code)
		self.assertEqual(self.payout_status(consults[0].name), "Paid")

	def test_pending_transfer_is_settled_by_the_hourly_check(self):
		name, consults = self.make_payout()
		self.paystack(create="pending", verify="success")
		self.assertEqual(payouts.submit_transfer(name), "Queued")
		self.assertEqual(payouts.refresh(name), "Paid")
		self.assertEqual(self.payout_status(consults[0].name), "Paid")

	def test_failed_transfer_returns_consults_to_due(self):
		name, consults = self.make_payout()
		self.paystack(create="pending", verify="reversed")
		payouts.submit_transfer(name)
		self.assertEqual(payouts.refresh(name), "Failed")
		self.assertEqual(self.payout_status(consults[0].name), "Due")

	def test_rejection_checks_the_reference_before_failing(self):
		name, _consults = self.make_payout()
		self.paystack(reject=True, verify="success")
		self.assertEqual(payouts.submit_transfer(name), "Paid")

		other = make_bookable_vet()
		completed(vet=other)
		payouts.mark_due()
		second = payouts.create_payout(other.name)
		payouts.approve(second)
		self.paystack(reject=True, verify=None)
		self.assertEqual(payouts.submit_transfer(second), "Failed")

	def test_vet_with_unapproved_bank_change_is_skipped(self):
		c = completed(vet=self.vet)
		frappe.db.set_value("Veterinarian", self.vet.name, "bank_details_changed", 1)
		payouts.mark_due()
		self.assertIsNone(payouts.create_payout(self.vet.name))
		self.assertEqual(self.payout_status(c.name), "Due")

	def test_vets_see_only_their_own_payouts(self):
		mine, _consults = self.make_payout(approved=False)
		other = make_bookable_vet()
		completed(vet=other)
		payouts.mark_due()
		theirs = payouts.create_payout(other.name)
		frappe.set_user(self.vet.user)
		visible = frappe.get_list("Vet Payout", pluck="name")
		self.assertIn(mine, visible)
		self.assertNotIn(theirs, visible)


class TestReports(IntegrationTestCase):
	def setUp(self):
		self.vet = make_bookable_vet()

	def tearDown(self):
		frappe.set_user("Administrator")

	def test_vet_earnings_shows_due_share(self):
		c = completed(vet=self.vet)
		payouts.mark_due()
		_columns, rows = vet_earnings({**WIDE, "vet": self.vet.name})
		self.assertEqual(len(rows), 1)
		self.assertEqual(flt(rows[0].due), flt(frappe.db.get_value(TC, c.name, "vet_share")))

	def test_vet_earnings_limits_vets_to_their_own_row(self):
		completed(vet=self.vet)
		other = make_bookable_vet()
		completed(vet=other)
		frappe.set_user(self.vet.user)
		_columns, rows = vet_earnings({**WIDE, "vet": other.name})
		self.assertEqual({r.vet for r in rows}, {self.vet.name})

	def test_reliability_and_revenue_reports_run(self):
		c = completed(vet=self.vet)
		frappe.db.set_value(TC, c.name, "status", "Vet No-Show")
		_columns, rows = vet_reliability(WIDE)
		row = next(r for r in rows if r["vet"] == self.vet.name)
		self.assertEqual(row["vet_no_show"], 1)
		columns, _rows, _message, chart = platform_revenue(WIDE)
		self.assertTrue(columns and chart)
