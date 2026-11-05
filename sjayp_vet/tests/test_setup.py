import frappe
from frappe.tests import IntegrationTestCase

from sjayp_vet.constants import ROLES
from sjayp_vet.setup.install import seed


class TestPhaseOneSetup(IntegrationTestCase):
	def test_roles_exist_with_correct_desk_access(self):
		for role, desk_access in ROLES.items():
			self.assertEqual(frappe.db.get_value("Role", role, "desk_access"), desk_access, role)

	def test_seed_is_idempotent(self):
		seed()
		counts = {dt: frappe.db.count(dt) for dt in ("Species", "Breed", "Consultation Type", "Vet Drug")}
		seed()
		self.assertEqual(counts, {dt: frappe.db.count(dt) for dt in counts})

	def test_consultation_type_rules(self):
		seed()
		advice = frappe.get_doc("Consultation Type", "General Advice")
		self.assertFalse(advice.requires_pet)
		self.assertFalse(advice.allows_prescription)
		self.assertTrue(frappe.db.get_value("Consultation Type", "Follow-up", "requires_parent_consult"))

	def test_settings_defaults(self):
		seed()
		self.assertEqual(frappe.db.get_single_value("Telemedicine Settings", "commission_percent"), 15)
		self.assertEqual(frappe.db.get_single_value("Telemedicine Settings", "refund_cutoff_hours"), 6)

	def test_controlled_drugs_are_flagged(self):
		seed()
		self.assertTrue(frappe.db.get_value("Vet Drug", "Ketamine", "controlled"))
		self.assertFalse(frappe.db.get_value("Vet Drug", "Amoxicillin", "controlled"))
