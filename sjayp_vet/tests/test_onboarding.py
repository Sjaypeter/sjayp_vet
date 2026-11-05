from io import BytesIO
from unittest.mock import patch

import frappe
from frappe.tests import IntegrationTestCase
from frappe.utils import add_days, today
from pypdf import PdfWriter

from sjayp_vet.api import onboarding, verification
from sjayp_vet.api.auth import create_vet_applicant
from sjayp_vet.tasks import pause_vets_with_expired_licences

PASSWORD = "Sjayp!Vet-Test-2026"
VERIFIER = "verifier@sjaypvet.test"
RESOLVE = "sjayp_vet.integrations.paystack.resolve_account"
CREATE = "sjayp_vet.integrations.paystack.create_recipient"


def make_verifier():
	if not frappe.db.exists("User", VERIFIER):
		frappe.get_doc(
			{
				"doctype": "User",
				"email": VERIFIER,
				"first_name": "Verifier",
				"send_welcome_email": 0,
				"roles": [{"role": "Vet Verifier"}],
			}
		).insert(ignore_permissions=True)


def blank_pdf():
	writer = PdfWriter()
	writer.add_blank_page(width=72, height=72)
	buffer = BytesIO()
	writer.write(buffer)
	return buffer.getvalue()


def private_file_for(user):
	frappe.set_user(user)
	try:
		return (
			frappe.get_doc(
				{
					"doctype": "File",
					"file_name": f"licence-{frappe.generate_hash(length=6)}.pdf",
					"content": blank_pdf(),
					"is_private": 1,
				}
			)
			.insert(ignore_permissions=True)
			.file_url
		)
	finally:
		frappe.set_user("Administrator")


def complete_application(user):
	licence_url = private_file_for(user)
	frappe.set_user(user)
	try:
		onboarding.save_application(
			{
				"vcn_registration_no": "VCN/12345",
				"licence_expiry": add_days(today(), 365),
				"licence_file": licence_url,
				"bank_code": "058",
				"account_number": "0123456789",
				"species_treated": [{"species": "Dog"}],
				"fees": [{"consultation_type": "General Consult", "fee": 10000}],
				"availability": [{"weekday": "Monday", "start_time": "09:00:00", "end_time": "12:00:00"}],
			}
		)
	finally:
		frappe.set_user("Administrator")


class TestVetOnboarding(IntegrationTestCase):
	def setUp(self):
		make_verifier()
		self.email = f"applicant.{frappe.generate_hash(length=8)}@sjaypvet.test"
		self.vet = create_vet_applicant(self.email, "Ada Obi", "0803 123 4567", PASSWORD, consent=1).name

	def tearDown(self):
		frappe.set_user("Administrator")

	def submit_and_start_review(self):
		complete_application(self.email)
		frappe.set_user(self.email)
		onboarding.submit_application()
		frappe.set_user(VERIFIER)
		verification.start_review(self.vet)

	def approve(self):
		self.submit_and_start_review()
		with patch(RESOLVE, return_value="ADA OBI"), patch(CREATE, return_value="RCP_test123"):
			verification.verify_bank(self.vet)
		verification.approve(self.vet)
		frappe.set_user("Administrator")

	def test_signup_creates_website_user_and_draft(self):
		self.assertEqual(frappe.db.get_value("User", self.email, "user_type"), "Website User")
		self.assertIn("Vet Applicant", frappe.get_roles(self.email))
		self.assertEqual(frappe.db.get_value("Veterinarian", self.vet, "verification_status"), "Draft")

	def test_incomplete_application_cannot_be_submitted(self):
		frappe.set_user(self.email)
		with self.assertRaises(frappe.ValidationError):
			onboarding.submit_application()

	def test_licence_must_be_own_private_file(self):
		frappe.set_user(self.email)
		with self.assertRaises(frappe.ValidationError):
			onboarding.save_application({"licence_file": "/files/public.pdf"})

	def test_applicant_cannot_use_reviewer_actions(self):
		frappe.set_user(self.email)
		with self.assertRaises(frappe.PermissionError):
			verification.start_review(self.vet)

	def test_full_approval_flow(self):
		self.submit_and_start_review()
		with self.assertRaises(frappe.ValidationError):
			verification.approve(self.vet)  # bank not verified yet

		with patch(RESOLVE, return_value="ADA OBI"), patch(CREATE, return_value="RCP_test123") as create:
			verification.verify_bank(self.vet)
			verification.verify_bank(self.vet)
			self.assertEqual(create.call_count, 1)

		verification.approve(self.vet)
		frappe.set_user("Administrator")
		self.assertEqual(frappe.db.get_value("Veterinarian", self.vet, "verification_status"), "Approved")
		roles = frappe.get_roles(self.email)
		self.assertIn("Veterinarian", roles)
		self.assertNotIn("Vet Applicant", roles)
		self.assertEqual(frappe.db.get_value("User", self.email, "user_type"), "System User")

	def test_rejected_application_can_be_resubmitted(self):
		complete_application(self.email)
		frappe.set_user(self.email)
		onboarding.submit_application()
		frappe.set_user(VERIFIER)
		verification.reject(self.vet, "Licence photo is unreadable")
		frappe.set_user(self.email)
		self.assertEqual(onboarding.get_application()["review_notes"], "Licence photo is unreadable")
		onboarding.submit_application()
		self.assertEqual(frappe.db.get_value("Veterinarian", self.vet, "verification_status"), "Submitted")

	def test_bank_change_after_approval_pauses_bookings(self):
		self.approve()
		frappe.db.set_value("Veterinarian", self.vet, "is_accepting_bookings", 1)
		frappe.set_user(self.email)
		vet = frappe.get_doc("Veterinarian", self.vet)
		vet.account_number = "9876543210"
		vet.save()
		frappe.set_user("Administrator")
		vet.reload()
		self.assertTrue(vet.bank_details_changed)
		self.assertFalse(vet.is_accepting_bookings)

	def test_expired_licence_pauses_bookings(self):
		self.approve()
		frappe.db.set_value(
			"Veterinarian", self.vet, {"is_accepting_bookings": 1, "licence_expiry": add_days(today(), -1)}
		)
		pause_vets_with_expired_licences()
		self.assertFalse(frappe.db.get_value("Veterinarian", self.vet, "is_accepting_bookings"))
