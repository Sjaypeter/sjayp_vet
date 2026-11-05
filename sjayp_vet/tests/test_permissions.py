import frappe
from frappe.tests import IntegrationTestCase

from sjayp_vet.api.auth import create_pet_owner
from sjayp_vet.api.pets import get_pet, save_pet

PASSWORD = "Sjayp!Vet-Test-2026"
OWNER_A = "owner.a@sjaypvet.test"
OWNER_B = "owner.b@sjaypvet.test"
VET_A = "vet.a@sjaypvet.test"
VET_B = "vet.b@sjaypvet.test"


def make_owner(email, full_name):
	existing = frappe.db.get_value("Pet Owner", {"user": email}, "name")
	if existing:
		return existing
	return create_pet_owner(email, full_name, "0803 123 4567", PASSWORD, consent=1).name


def make_vet(email):
	if not frappe.db.exists("User", email):
		frappe.get_doc(
			{
				"doctype": "User",
				"email": email,
				"first_name": email.split("@")[0],
				"send_welcome_email": 0,
				"roles": [{"role": "Veterinarian"}],
			}
		).insert(ignore_permissions=True)
	existing = frappe.db.get_value("Veterinarian", {"user": email}, "name")
	if existing:
		return existing
	return (
		frappe.get_doc({"doctype": "Veterinarian", "user": email, "full_name": email.split("@")[0]})
		.insert(ignore_permissions=True)
		.name
	)


def make_pet_as(user, pet_name):
	frappe.set_user(user)
	try:
		return save_pet({"pet_name": pet_name, "species": "Dog", "breed": "Boerboel (Dog)", "sex": "Male"})[
			"name"
		]
	finally:
		frappe.set_user("Administrator")


class TestOwnerIsolation(IntegrationTestCase):
	def setUp(self):
		self.owner_a = make_owner(OWNER_A, "Owner Alpha")
		self.owner_b = make_owner(OWNER_B, "Owner Beta")
		self.pet_a = make_pet_as(OWNER_A, "Rex")
		self.pet_b = make_pet_as(OWNER_B, "Bingo")

	def tearDown(self):
		frappe.set_user("Administrator")

	def test_phone_is_normalised(self):
		self.assertEqual(frappe.db.get_value("Pet Owner", self.owner_a, "phone"), "+2348031234567")

	def test_owner_lists_only_own_pets(self):
		frappe.set_user(OWNER_A)
		names = frappe.get_list("Pet", pluck="name")
		self.assertIn(self.pet_a, names)
		self.assertNotIn(self.pet_b, names)

	def test_owner_cannot_read_other_owners_pet(self):
		self.assertFalse(frappe.has_permission("Pet", "read", doc=self.pet_b, user=OWNER_A))
		frappe.set_user(OWNER_A)
		with self.assertRaises(frappe.PermissionError):
			get_pet(self.pet_b)

	def test_owner_cannot_write_through_rest(self):
		frappe.set_user(OWNER_A)
		pet = frappe.get_doc("Pet", self.pet_a)
		pet.pet_name = "Hacked"
		with self.assertRaises(frappe.PermissionError):
			pet.save()

	def test_breed_must_match_species(self):
		frappe.set_user(OWNER_A)
		with self.assertRaises(frappe.ValidationError):
			save_pet({"pet_name": "Tom", "species": "Dog", "breed": "Persian (Cat)"})


class TestVetAccess(IntegrationTestCase):
	def setUp(self):
		self.vet_a = make_vet(VET_A)
		self.vet_b = make_vet(VET_B)
		make_owner(OWNER_A, "Owner Alpha")

	def tearDown(self):
		frappe.set_user("Administrator")

	def test_guests_and_owners_cannot_read_vets(self):
		self.assertFalse(frappe.has_permission("Veterinarian", "read", user="Guest"))
		self.assertFalse(frappe.has_permission("Veterinarian", "read", user=OWNER_A))

	def test_vet_sees_only_own_record(self):
		self.assertTrue(frappe.has_permission("Veterinarian", "read", doc=self.vet_a, user=VET_A))
		self.assertFalse(frappe.has_permission("Veterinarian", "read", doc=self.vet_b, user=VET_A))

	def test_vet_cannot_approve_themselves(self):
		frappe.set_user(VET_A)
		doc = frappe.get_doc("Veterinarian", self.vet_a)
		doc.verification_status = "Approved"
		doc.save()
		self.assertEqual(frappe.db.get_value("Veterinarian", self.vet_a, "verification_status"), "Draft")

	def test_overlapping_availability_rejected(self):
		doc = frappe.get_doc("Veterinarian", self.vet_a)
		doc.set(
			"availability",
			[
				{"weekday": "Monday", "start_time": "09:00:00", "end_time": "12:00:00"},
				{"weekday": "Monday", "start_time": "11:00:00", "end_time": "13:00:00"},
			],
		)
		with self.assertRaises(frappe.ValidationError):
			doc.save()

	def test_fee_outside_bounds_rejected(self):
		doc = frappe.get_doc("Veterinarian", self.vet_a)
		doc.set("fees", [{"consultation_type": "General Consult", "fee": 1000}])
		with self.assertRaises(frappe.ValidationError):
			doc.save()
