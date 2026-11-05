from unittest.mock import patch

import frappe
from frappe.tests import IntegrationTestCase
from frappe.utils import add_to_date, now_datetime

from sjayp_vet import booking, notifications
from sjayp_vet.integrations import termii
from sjayp_vet.tests.factories import at, booking_day, make_bookable_vet, make_owner, make_pet

TC = "Teleconsultation"


def confirmed_consult(vet=None, owner=None, time="09:00:00", **values):
	vet = vet or make_bookable_vet()
	owner = owner or make_owner()
	name = booking.create_hold(
		owner.name, vet.name, "General Consult", at(booking_day(), time), pet=make_pet(owner).name
	).name
	frappe.db.set_value(TC, name, {"status": "Confirmed", "payment_status": "Paid", **values})
	return frappe._dict(name=name, vet=vet, owner=owner)


def calls_for(mock, consult):
	return [c for c in mock.call_args_list if c.kwargs.get("doc") and c.kwargs["doc"].name == consult]


class TestNotifications(IntegrationTestCase):
	def setUp(self):
		self.email = patch("sjayp_vet.notifications.send_email").start()
		self.sms = patch("sjayp_vet.notifications.queue_sms").start()
		self.addCleanup(patch.stopall)

	def shift(self, consult, booked_days_ago=0, **ahead):
		start = add_to_date(now_datetime(), **ahead)
		frappe.db.set_value(
			TC,
			consult,
			{
				"scheduled_start": start,
				"scheduled_end": add_to_date(start, minutes=30),
				"creation": add_to_date(now_datetime(), days=-booked_days_ago),
			},
		)

	def test_confirmation_goes_out_once(self):
		c = confirmed_consult()
		notifications.send_confirmations()
		notifications.send_confirmations()
		self.assertEqual(len(calls_for(self.email, c.name)), 2)
		self.assertEqual(len(calls_for(self.sms, c.name)), 1)
		self.assertEqual(frappe.db.get_value(TC, c.name, "confirmation_sent"), 1)

	def test_day_before_reminder_goes_out_once(self):
		c = confirmed_consult(confirmation_sent=1)
		self.shift(c.name, booked_days_ago=3, hours=20)
		notifications.send_reminders()
		notifications.send_reminders()
		self.assertEqual(len(calls_for(self.email, c.name)), 1)
		self.assertEqual(calls_for(self.sms, c.name), [])

	def test_late_booking_skips_day_before_reminder(self):
		c = confirmed_consult(confirmation_sent=1)
		self.shift(c.name, booked_days_ago=0, hours=20)
		notifications.send_reminders()
		self.assertEqual(calls_for(self.email, c.name), [])
		self.assertEqual(frappe.db.get_value(TC, c.name, "reminder_24h_sent"), 1)

	def test_starting_soon_reminder_goes_out_once(self):
		c = confirmed_consult(confirmation_sent=1)
		self.shift(c.name, booked_days_ago=3, minutes=32)
		notifications.send_reminders()
		notifications.send_reminders()
		self.assertEqual(len(calls_for(self.email, c.name)), 2)
		self.assertEqual(len(calls_for(self.sms, c.name)), 1)
		self.assertEqual(frappe.db.get_value(TC, c.name, "reminder_30m_sent"), 1)

	def test_cancelled_consults_get_nothing(self):
		c = confirmed_consult(confirmation_sent=1)
		self.shift(c.name, booked_days_ago=3, minutes=32)
		frappe.db.set_value(TC, c.name, "status", "Cancelled")
		notifications.send_reminders()
		self.assertEqual(calls_for(self.email, c.name), [])
		self.assertEqual(frappe.db.get_value(TC, c.name, "reminder_30m_sent"), 0)


class TestTermii(IntegrationTestCase):
	def test_number_format(self):
		self.assertEqual(termii.to_msisdn("+234 801 234 5678"), "2348012345678")
		self.assertEqual(termii.to_msisdn("08012345678"), "2348012345678")
		self.assertIsNone(termii.to_msisdn("12345"))

	def test_skipped_when_disabled(self):
		with (
			patch("sjayp_vet.integrations.termii.config", return_value=None),
			patch("sjayp_vet.integrations.termii.requests.post") as post,
		):
			self.assertIsNone(termii.send_sms("08012345678", "hello"))
		post.assert_not_called()

	def test_sends_plain_sms(self):
		cfg = frappe._dict(
			api_key="key", sender_id="SjaypVet", base_url="https://termii.test", channel="generic"
		)
		with (
			patch("sjayp_vet.integrations.termii.config", return_value=cfg),
			patch("sjayp_vet.integrations.termii.requests.post") as post,
		):
			post.return_value.status_code = 200
			post.return_value.json.return_value = {"message_id": "m-1"}
			self.assertEqual(termii.send_sms("08012345678", "hello"), "m-1")
		self.assertEqual(post.call_args.args[0], "https://termii.test/api/sms/send")
		payload = post.call_args.kwargs["json"]
		self.assertEqual(
			(payload["to"], payload["from"], payload["sms"]), ("2348012345678", "SjaypVet", "hello")
		)
