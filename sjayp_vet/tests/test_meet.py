from unittest.mock import Mock, patch

import frappe
from frappe.tests import IntegrationTestCase
from frappe.utils import add_to_date, now_datetime

from sjayp_vet import booking, meet
from sjayp_vet.api.consult import join
from sjayp_vet.api.google import callback
from sjayp_vet.integrations import google
from sjayp_vet.tests.factories import at, booking_day, connect_google, make_bookable_vet, make_owner, make_pet

G = "sjayp_vet.integrations.google"
TC = "Teleconsultation"
LINK = "https://meet.google.com/abc-defg-hij"


def fake_calendar(responses):
	calls = []

	def _call(method, token, path="", **kwargs):
		calls.append((method, path, kwargs))
		status, body = responses.pop(0)
		return Mock(status_code=status, json=lambda body=body: body, text=str(body))

	return _call, calls


class MeetTestCase(IntegrationTestCase):
	def setUp(self):
		self.vet = make_bookable_vet()
		connect_google(self.vet)
		self.owner = make_owner()
		self.consult = booking.create_hold(
			self.owner.name,
			self.vet.name,
			"General Consult",
			at(booking_day(), "09:00:00"),
			pet=make_pet(self.owner).name,
		)
		frappe.db.set_value(TC, self.consult.name, {"status": "Confirmed", "payment_status": "Paid"})
		patcher = patch(f"{G}.refresh_access_token", return_value={"access_token": "at"})
		patcher.start()
		self.addCleanup(patcher.stop)

	def field(self, fieldname):
		return frappe.db.get_value(TC, self.consult.name, fieldname)


class TestEnsureMeet(MeetTestCase):
	def test_confirmed_consult_gets_a_link(self):
		eid = meet.event_id(self.consult.name)
		fake, calls = fake_calendar([(200, {"id": eid, "hangoutLink": LINK})])
		with patch(f"{G}.calendar", side_effect=fake):
			self.assertEqual(meet.ensure_meet(self.consult.name), LINK)
		self.assertEqual(self.field("meet_status"), "Created")
		method, _path, kwargs = calls[0]
		self.assertEqual(method, "POST")
		self.assertEqual(kwargs["params"]["sendUpdates"], "all")
		self.assertEqual(kwargs["json"]["attendees"][0]["email"], self.owner.user)

	def test_retry_recovers_existing_event_and_stops_once_created(self):
		eid = meet.event_id(self.consult.name)
		fake, calls = fake_calendar([(409, {}), (200, {"id": eid, "hangoutLink": LINK})])
		with patch(f"{G}.calendar", side_effect=fake):
			meet.ensure_meet(self.consult.name)
			meet.ensure_meet(self.consult.name)
		self.assertEqual([c[0] for c in calls], ["POST", "GET"])
		self.assertEqual(self.field("meet_url"), LINK)

	def test_pending_conference_is_polled(self):
		eid = meet.event_id(self.consult.name)
		pending = {"id": eid, "conferenceData": {"createRequest": {"status": {"statusCode": "pending"}}}}
		fake, _calls = fake_calendar([(200, pending), (200, {"id": eid, "hangoutLink": LINK})])
		with patch(f"{G}.calendar", side_effect=fake), patch("sjayp_vet.meet.time.sleep"):
			self.assertEqual(meet.ensure_meet(self.consult.name), LINK)

	def test_revoked_google_access_pauses_the_vet(self):
		with patch(f"{G}.refresh_access_token", side_effect=google.GoogleAuthError("invalid_grant")):
			self.assertIsNone(meet.ensure_meet(self.consult.name))
		self.assertEqual(self.field("meet_status"), "Failed")
		self.assertEqual(
			frappe.db.get_value("Veterinarian", self.vet.name, ["google_status", "is_accepting_bookings"]),
			("Expired", 0),
		)
		with self.assertRaises(booking.SlotUnavailable):
			booking.create_hold(
				make_owner().name, self.vet.name, "General Advice", at(booking_day(), "11:00:00")
			)

	def test_link_never_created_cancels_and_refunds(self):
		start = add_to_date(now_datetime(), minutes=-1)
		frappe.db.set_value(
			TC,
			self.consult.name,
			{
				"scheduled_start": start,
				"scheduled_end": add_to_date(start, minutes=30),
				"meet_status": "Failed",
			},
		)
		meet.retry_missing_meet_links()
		self.assertEqual(self.field("status"), "Cancelled")
		self.assertEqual(self.field("refund_status"), "Due")


class TestJoin(MeetTestCase):
	def tearDown(self):
		frappe.set_user("Administrator")

	def test_join_window_and_attendance(self):
		frappe.db.set_value(TC, self.consult.name, {"meet_url": LINK, "meet_status": "Created"})
		frappe.set_user(self.owner.user)
		with self.assertRaises(frappe.ValidationError):
			join(self.consult.name)  # two days early

		frappe.set_user("Administrator")
		start = add_to_date(now_datetime(), minutes=5)
		frappe.db.set_value(
			TC, self.consult.name, {"scheduled_start": start, "scheduled_end": add_to_date(start, minutes=30)}
		)
		frappe.set_user(self.owner.user)
		self.assertEqual(join(self.consult.name)["meet_url"], LINK)
		self.assertTrue(self.field("owner_joined_at"))

	def test_strangers_cannot_join(self):
		frappe.set_user(make_owner().user)
		with self.assertRaises(frappe.PermissionError):
			join(self.consult.name)


class TestOAuthCallback(IntegrationTestCase):
	def test_unknown_state_is_rejected(self):
		with self.assertRaises(frappe.PermissionError):
			callback(code="abc", state="not-a-real-state")
