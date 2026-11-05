import frappe
from frappe.tests import IntegrationTestCase

from sjayp_vet import booking
from sjayp_vet.api.booking import my_consults
from sjayp_vet.api.portal import session_flags
from sjayp_vet.api.vets import reference_data
from sjayp_vet.tests.factories import at, booking_day, make_bookable_vet, make_owner, make_pet


class TestPortalApi(IntegrationTestCase):
	def tearDown(self):
		frappe.set_user("Administrator")

	def test_reference_data_is_public(self):
		frappe.set_user("Guest")
		data = reference_data()
		self.assertIn("Dog", data["species"])
		advice = next(t for t in data["consultation_types"] if t.name == "General Advice")
		self.assertFalse(advice.requires_pet)
		self.assertTrue(advice.max_fee)

	def test_my_consults_include_names(self):
		vet, owner = make_bookable_vet(), make_owner()
		booking.create_hold(
			owner.name, vet.name, "General Consult", at(booking_day(), "09:00:00"), pet=make_pet(owner).name
		)
		frappe.set_user(owner.user)
		row = my_consults()[0]
		self.assertEqual((row.vet_name, row.pet_name), ("Dr Test", "Rex"))

	def test_session_flags(self):
		owner = make_owner()
		self.assertTrue(session_flags(owner.user)["is_pet_owner"])
		self.assertFalse(session_flags("Guest")["is_pet_owner"])
