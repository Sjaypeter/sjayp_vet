import hashlib
import hmac
import json
from unittest.mock import patch

import frappe
from frappe.tests import IntegrationTestCase
from frappe.utils import add_to_date, now_datetime

from sjayp_vet import booking, payments
from sjayp_vet.api.webhooks import process_event
from sjayp_vet.tests.factories import at, booking_day, make_bookable_vet, make_owner, make_pet

PS = "sjayp_vet.integrations.paystack"
SECRET = "sk_test_secret"
TC = "Teleconsultation"


def tx_for(payment, **overrides):
	return {
		"status": "success",
		"reference": payment.reference,
		"amount": payment.amount_kobo,
		"currency": "NGN",
		"metadata": {"consult": payment.consult},
		"fees": 25000,
		"channel": "card",
		**overrides,
	}


def fake_init(**kwargs):
	return {
		"authorization_url": "https://checkout.paystack.com/test",
		"access_code": "AC_test",
		"reference": kwargs["reference"],
	}


class PaymentTestCase(IntegrationTestCase):
	def setUp(self):
		self.vet = make_bookable_vet()
		self.day = booking_day()
		self.owner = make_owner()
		pet = make_pet(self.owner)
		self.consult = booking.create_hold(
			self.owner.name, self.vet.name, "General Consult", at(self.day, "09:00:00"), pet=pet.name
		)
		patcher = patch(f"{PS}.initialize_transaction", side_effect=fake_init)
		self.init_mock = patcher.start()
		self.addCleanup(patcher.stop)
		reference = payments.init_payment(self.consult.name)["reference"]
		self.payment = frappe.get_doc("Consultation Payment", reference)

	def status(self, *fields):
		return frappe.db.get_value(TC, self.consult.name, list(fields) if len(fields) > 1 else fields[0])


class TestCheckout(PaymentTestCase):
	def test_amount_in_kobo_and_checkout_reused(self):
		self.assertEqual(self.payment.amount_kobo, 1_000_000)
		again = payments.init_payment(self.consult.name)
		self.assertEqual(again["reference"], self.payment.reference)
		self.assertEqual(self.init_mock.call_count, 1)

	def test_refused_when_hold_nearly_over(self):
		frappe.db.set_value(TC, self.consult.name, "hold_expires_at", add_to_date(now_datetime(), minutes=2))
		with self.assertRaises(frappe.ValidationError):
			payments.init_payment(self.consult.name)


class TestConfirmation(PaymentTestCase):
	def test_success_confirms_consult(self):
		payments.apply_verified_payment(tx_for(self.payment))
		self.assertEqual(self.status("status", "payment_status"), ("Confirmed", "Paid"))
		self.assertEqual(frappe.db.get_value("Consultation Payment", self.payment.name, "paystack_fee"), 250)

	def test_duplicate_events_are_ignored(self):
		payments.apply_verified_payment(tx_for(self.payment))
		payments.apply_verified_payment(tx_for(self.payment))
		self.assertEqual(frappe.db.count("Consultation Refund", {"payment": self.payment.name}), 0)

	def test_amount_mismatch_fails_payment(self):
		payments.apply_verified_payment(tx_for(self.payment, amount=100))
		self.assertEqual(frappe.db.get_value("Consultation Payment", self.payment.name, "status"), "Failed")
		self.assertEqual(self.status("status"), "Pending Payment")

	def test_late_payment_with_free_slot_confirms(self):
		frappe.db.set_value(
			TC,
			self.consult.name,
			{"status": "Expired", "hold_expires_at": add_to_date(now_datetime(), minutes=-5)},
		)
		payments.apply_verified_payment(tx_for(self.payment))
		self.assertEqual(self.status("status"), "Confirmed")

	def test_late_payment_with_taken_slot_is_refunded(self):
		frappe.db.set_value(
			TC,
			self.consult.name,
			{"status": "Expired", "hold_expires_at": add_to_date(now_datetime(), minutes=-5)},
		)
		rival = make_owner()
		booking.create_hold(
			rival.name, self.vet.name, "General Consult", at(self.day, "09:00:00"), pet=make_pet(rival).name
		)
		payments.apply_verified_payment(tx_for(self.payment))
		self.assertEqual(frappe.db.get_value("Consultation Payment", self.payment.name, "status"), "Orphaned")
		self.assertTrue(
			frappe.db.exists("Consultation Refund", {"payment": self.payment.name, "for_orphan_payment": 1})
		)
		self.assertEqual(self.status("status"), "Expired")

	def test_expiry_checks_paystack_first(self):
		frappe.db.set_value(TC, self.consult.name, "hold_expires_at", add_to_date(now_datetime(), minutes=-1))
		with patch(f"{PS}.verify_transaction", return_value=tx_for(self.payment)):
			self.assertNotIn(self.consult.name, booking.expire_holds())
		self.assertEqual(self.status("status"), "Confirmed")


class TestWebhook(PaymentTestCase):
	def sign(self, body):
		return hmac.new(SECRET.encode(), body, hashlib.sha512).hexdigest()

	def test_bad_signature_is_rejected(self):
		with patch(f"{PS}._secret_key", return_value=SECRET), self.assertRaises(frappe.PermissionError):
			process_event(b'{"event": "charge.success"}', "not-a-signature")

	def test_signed_charge_success_confirms(self):
		body = json.dumps({"event": "charge.success", "data": {"reference": self.payment.reference}}).encode()
		with (
			patch(f"{PS}._secret_key", return_value=SECRET),
			patch(f"{PS}.verify_transaction", return_value=tx_for(self.payment)),
		):
			process_event(body, self.sign(body))
		self.assertEqual(self.status("status"), "Confirmed")


class TestRefunds(PaymentTestCase):
	def test_refund_lifecycle(self):
		payments.apply_verified_payment(tx_for(self.payment))
		booking.cancel(self.consult.name, "Owner")  # 2 days ahead: refundable
		refund = frappe.db.get_value("Consultation Refund", {"payment": self.payment.name})
		self.assertTrue(refund)

		with patch(f"{PS}.create_refund", return_value={"id": 12345, "status": "pending"}):
			payments.submit_refund(refund)
		self.assertEqual(self.status("refund_status"), "Processing")

		payments.apply_refund_event(
			"refund.processed", {"id": 12345, "transaction_reference": self.payment.reference}
		)
		self.assertEqual(frappe.db.get_value("Consultation Refund", refund, "status"), "Processed")
		self.assertEqual(self.status("refund_status", "payment_status"), ("Refunded", "Refunded"))
