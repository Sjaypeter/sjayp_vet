import frappe
from frappe.tests import IntegrationTestCase

from sjayp_vet import reviews
from sjayp_vet.api.booking import my_consults
from sjayp_vet.api.reviews import submit
from sjayp_vet.tests.factories import make_owner
from sjayp_vet.tests.test_notifications import confirmed_consult

TC = "Teleconsultation"


class TestReviews(IntegrationTestCase):
	def setUp(self):
		self.c = confirmed_consult()
		frappe.db.set_value(TC, self.c.name, "status", "Completed")

	def tearDown(self):
		frappe.set_user("Administrator")

	def rating(self):
		return frappe.db.get_value(
			"Veterinarian", self.c.vet.name, ["rating_avg", "rating_count"], as_dict=True
		)

	def test_owner_rates_completed_consult(self):
		frappe.set_user(self.c.owner.user)
		submit(self.c.name, 5, "Very thorough")
		frappe.set_user("Administrator")
		row = self.rating()
		self.assertEqual((row.rating_avg, row.rating_count), (5.0, 1))

	def test_one_review_per_consult(self):
		frappe.set_user(self.c.owner.user)
		submit(self.c.name, 4)
		with self.assertRaises(frappe.ValidationError):
			submit(self.c.name, 1)

	def test_only_finished_consults(self):
		frappe.db.set_value(TC, self.c.name, "status", "Confirmed")
		frappe.set_user(self.c.owner.user)
		with self.assertRaises(frappe.ValidationError):
			submit(self.c.name, 5)

	def test_strangers_cannot_rate(self):
		frappe.set_user(make_owner().user)
		with self.assertRaises(frappe.PermissionError):
			submit(self.c.name, 1)

	def test_unpublishing_updates_the_average(self):
		second = confirmed_consult(vet=self.c.vet, owner=self.c.owner, time="10:00:00")
		frappe.db.set_value(TC, second.name, "status", "Completed")
		reviews.submit(self.c.owner.name, self.c.name, 5)
		reviews.submit(self.c.owner.name, second.name, 3)
		self.assertEqual(self.rating().rating_avg, 4.0)

		review = frappe.get_doc("Vet Review", second.name)
		review.is_published = 0
		review.save()
		row = self.rating()
		self.assertEqual((row.rating_avg, row.rating_count), (5.0, 1))

	def test_public_reviews_show_first_name_only(self):
		reviews.submit(self.c.owner.name, self.c.name, 5, "Great")
		data = reviews.public_reviews(self.c.vet.name)
		self.assertEqual(len(data["reviews"]), 1)
		review = data["reviews"][0]
		self.assertNotIn("pet_owner", review)
		self.assertNotIn(" ", review["author"])

	def test_my_consults_marks_reviewed(self):
		frappe.set_user(self.c.owner.user)
		self.assertFalse(my_consults()[0].reviewed)
		submit(self.c.name, 5)
		self.assertTrue(my_consults()[0].reviewed)
