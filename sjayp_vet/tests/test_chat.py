import frappe
from frappe.core.doctype.file.file import has_permission as file_has_permission
from frappe.tests import IntegrationTestCase
from frappe.utils import add_to_date, now_datetime

from sjayp_vet import booking, chat, consultations
from sjayp_vet.api.booking import my_consults
from sjayp_vet.tests.factories import at, booking_day, make_bookable_vet, make_owner, make_pet
from sjayp_vet.tests.test_onboarding import blank_pdf

TC = "Teleconsultation"


class TestChat(IntegrationTestCase):
	def setUp(self):
		self.vet = make_bookable_vet()
		self.owner = make_owner()
		self.consult = booking.create_hold(
			self.owner.name,
			self.vet.name,
			"General Consult",
			at(booking_day(), "09:00:00"),
			pet=make_pet(self.owner).name,
		).name
		frappe.db.set_value(TC, self.consult, {"status": "Confirmed", "payment_status": "Paid"})

	def tearDown(self):
		frappe.set_user("Administrator")

	def close_window(self):
		frappe.db.set_value(
			TC,
			self.consult,
			{"status": "Completed", "follow_up_until": add_to_date(now_datetime(), minutes=-1)},
		)

	def test_owner_and_vet_exchange_messages(self):
		frappe.set_user(self.owner.user)
		sent = chat.send(self.consult, "He has been vomiting since this morning.")
		self.assertEqual(sent["sender_role"], "Owner")

		frappe.set_user(self.vet.user)
		chat.send(self.consult, "Is he still drinking water?")
		thread = chat.list_messages(self.consult)
		self.assertEqual([m.sender_role for m in thread["messages"]], ["Owner", "Vet"])
		self.assertTrue(frappe.db.get_value("Consultation Message", sent["name"], "read_at"))

	def test_strangers_are_blocked(self):
		frappe.set_user(make_owner().user)
		with self.assertRaises(frappe.PermissionError):
			chat.send(self.consult, "hello")
		with self.assertRaises(frappe.PermissionError):
			chat.list_messages(self.consult)

	def test_chat_closes_after_follow_up_window(self):
		self.close_window()
		frappe.set_user(self.owner.user)
		with self.assertRaises(frappe.ValidationError):
			chat.send(self.consult, "One more question")

	def test_long_messages_are_rejected(self):
		frappe.set_user(self.owner.user)
		with self.assertRaises(frappe.ValidationError):
			chat.send(self.consult, "x" * (chat.MAX_BODY + 1))

	def test_attachment_is_shared_only_with_the_vet(self):
		frappe.set_user(self.owner.user)
		file = frappe.get_doc(
			{"doctype": "File", "file_name": "wound.pdf", "content": blank_pdf(), "is_private": 1}
		).insert(ignore_permissions=True)
		message = chat.send(self.consult, "Photo of the wound", attachment=file.file_url)
		frappe.set_user("Administrator")
		file.reload()
		self.assertEqual(
			(file.attached_to_doctype, file.attached_to_name), ("Consultation Message", message["name"])
		)
		self.assertTrue(file_has_permission(file, "read", user=self.vet.user))
		self.assertFalse(file_has_permission(file, "read", user=make_owner().user))

		frappe.set_user(self.vet.user)
		with self.assertRaises(frappe.ValidationError):
			chat.send(self.consult, "reusing their file", attachment=file.file_url)

	def test_unread_count_in_my_consults(self):
		frappe.set_user(self.vet.user)
		chat.send(self.consult, "Please share a photo.")
		frappe.set_user(self.owner.user)
		self.assertEqual(my_consults()[0].unread, 1)
		chat.list_messages(self.consult)
		self.assertEqual(my_consults()[0].unread, 0)

	def test_hourly_job_closes_finished_consults(self):
		self.close_window()
		consultations.close_finished()
		self.assertEqual(frappe.db.get_value(TC, self.consult, "status"), "Closed")
