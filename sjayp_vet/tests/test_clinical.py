from unittest.mock import patch

import frappe
from frappe.tests import IntegrationTestCase
from frappe.utils import add_to_date, get_datetime, now_datetime

from sjayp_vet import booking
from sjayp_vet.api import clinical as clinical_api
from sjayp_vet.api import documents
from sjayp_vet.tests.factories import (
	at,
	booking_day,
	consult_in_progress,
	make_bookable_vet,
	make_owner,
	make_pet,
)

TC = "Teleconsultation"
AMOXICILLIN = {
	"drug": "Amoxicillin",
	"dose": "20 mg/kg",
	"route": "Oral",
	"frequency": "Twice daily",
	"duration": "7 days",
}


class ClinicalTestCase(IntegrationTestCase):
	def setUp(self):
		self.vet = make_bookable_vet(species=("Dog", "Goat"))
		self.owner = make_owner()
		self.pet = make_pet(self.owner)
		self.consult = consult_in_progress(self.vet, self.owner, self.pet)

	def tearDown(self):
		frappe.set_user("Administrator")

	def as_vet(self):
		frappe.set_user(self.vet.user)

	def prescription(self, consult=None, items=None):
		return frappe.get_doc(
			{
				"doctype": "Vet Prescription",
				"consult": consult or self.consult,
				"items": items or [AMOXICILLIN],
			}
		)

	def write_note(self, outcome, assessment="Mild gastroenteritis"):
		self.as_vet()
		note = frappe.get_doc("Consult Note", clinical_api.open_note(self.consult))
		note.update({"assessment": assessment, "outcome": outcome, "owner_summary": "Bland diet for 3 days."})
		note.save()


class TestLifecycle(ClinicalTestCase):
	def test_start_only_inside_join_window(self):
		owner = make_owner()
		hold = booking.create_hold(
			owner.name,
			self.vet.name,
			"General Consult",
			at(booking_day(), "10:00:00"),
			pet=make_pet(owner).name,
		)
		frappe.db.set_value(TC, hold.name, {"status": "Confirmed", "payment_status": "Paid"})
		self.as_vet()
		with self.assertRaises(frappe.ValidationError):
			clinical_api.start_consult(hold.name)  # two days early

		frappe.set_user("Administrator")
		start = add_to_date(now_datetime(), minutes=5)
		frappe.db.set_value(
			TC, hold.name, {"scheduled_start": start, "scheduled_end": add_to_date(start, minutes=30)}
		)
		self.as_vet()
		self.assertEqual(clinical_api.start_consult(hold.name), "In Progress")

	def test_other_vets_cannot_act(self):
		frappe.set_user(make_bookable_vet().user)
		with self.assertRaises(frappe.PermissionError):
			clinical_api.end_consult(self.consult)

	def test_complete_needs_assessment_and_outcome(self):
		self.as_vet()
		with self.assertRaises(frappe.ValidationError):
			clinical_api.complete_consult(self.consult)
		self.write_note("Resolved")
		self.assertEqual(clinical_api.complete_consult(self.consult), "Completed")
		follow_up = get_datetime(frappe.db.get_value(TC, self.consult, "follow_up_until"))
		self.assertGreater(follow_up, add_to_date(now_datetime(), days=6))

	def test_prescription_outcome_needs_submitted_prescription(self):
		self.write_note("Prescription issued")
		with self.assertRaises(frappe.ValidationError):
			clinical_api.complete_consult(self.consult)
		rx = self.prescription().insert()
		rx.submit()
		self.assertEqual(clinical_api.complete_consult(self.consult), "Completed")


class TestPrescriptionRules(ClinicalTestCase):
	def test_controlled_drugs_are_blocked(self):
		self.as_vet()
		with self.assertRaises(frappe.ValidationError):
			self.prescription(items=[{**AMOXICILLIN, "drug": "Ketamine"}]).insert()

	def test_general_advice_cannot_prescribe(self):
		advice = consult_in_progress(
			self.vet, make_owner(), consultation_type="General Advice", time="11:00:00"
		)
		self.as_vet()
		with self.assertRaises(frappe.ValidationError):
			self.prescription(consult=advice).insert()

	def test_food_animals_need_withdrawal_period(self):
		goat_owner = make_owner()
		goat = make_pet(goat_owner, species="Goat", breed="Red Sokoto (Goat)")
		consult = consult_in_progress(self.vet, goat_owner, goat, time="10:00:00")
		self.as_vet()
		with self.assertRaises(frappe.ValidationError):
			self.prescription(consult=consult).insert()
		self.prescription(
			consult=consult, items=[{**AMOXICILLIN, "withdrawal_period": "Meat 14 days"}]
		).insert()


class TestRecordAccess(ClinicalTestCase):
	def test_owner_cannot_read_clinical_notes(self):
		self.write_note("Resolved")
		self.assertFalse(
			frappe.has_permission("Consult Note", "read", doc=self.consult, user=self.owner.user)
		)

	def test_owner_downloads_own_prescription_only(self):
		self.as_vet()
		rx = self.prescription().insert()
		rx.submit()
		html = documents.render(rx)
		self.assertIn("Rex", html)
		self.assertIn("Amoxicillin", html)

		with patch("sjayp_vet.api.documents.get_pdf", return_value=b"%PDF-test"):
			frappe.set_user(self.owner.user)
			documents.download("Vet Prescription", rx.name)
			self.assertEqual(frappe.local.response.filecontent, b"%PDF-test")

			frappe.set_user(make_owner().user)
			with self.assertRaises(frappe.PermissionError):
				documents.download("Vet Prescription", rx.name)
