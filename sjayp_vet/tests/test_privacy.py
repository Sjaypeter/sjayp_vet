from unittest.mock import patch

import frappe
from frappe.tests import IntegrationTestCase

from sjayp_vet import privacy
from sjayp_vet.tests.factories import make_owner, make_pet
from sjayp_vet.tests.test_notifications import confirmed_consult

TC = "Teleconsultation"


class TestPrivacy(IntegrationTestCase):
	def test_export_contains_only_the_owners_data(self):
		mine = confirmed_consult()
		theirs = confirmed_consult()
		data = privacy.export(mine.owner.name)
		self.assertEqual(data["account"].user, mine.owner.user)
		self.assertEqual([c.name for c in data["consultations"]], [mine.name])
		self.assertNotIn(theirs.name, frappe.as_json(data))
		self.assertTrue(data["pets"])

	def test_deletion_blocked_while_a_consult_is_active(self):
		c = confirmed_consult()
		with self.assertRaises(frappe.ValidationError):
			privacy.request_deletion(c.owner.name)

	def test_deletion_request_is_created_once(self):
		owner = make_owner()
		make_pet(owner)
		with patch("frappe.sendmail"):
			first = privacy.request_deletion(owner.name)
			second = privacy.request_deletion(owner.name)
		self.assertTrue(frappe.db.exists("Personal Data Deletion Request", first["name"]))
		self.assertEqual(first["name"], second["name"])
		self.assertEqual(privacy.deletion_status(owner.name)["name"], first["name"])
