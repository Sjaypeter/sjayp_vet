import threading

import frappe
from frappe.tests import IntegrationTestCase
from frappe.utils import add_to_date, get_datetime, now_datetime

from sjayp_vet import booking
from sjayp_vet.tests.factories import at, booking_day, make_bookable_vet, make_owner, make_pet

TC = "Teleconsultation"


class TestSlots(IntegrationTestCase):
	def setUp(self):
		self.vet = make_bookable_vet()
		self.day = booking_day()

	def test_slots_follow_availability_and_duration(self):
		slots = booking.generate_slots(self.vet, "General Consult", self.day)
		self.assertEqual(len(slots), 6)  # 09:00-12:00 in 30-minute slots
		self.assertEqual(slots[0][0], at(self.day, "09:00:00"))

	def test_time_off_removes_slots(self):
		frappe.get_doc(
			{
				"doctype": "Vet Time Off",
				"vet": self.vet.name,
				"from_datetime": at(self.day, "10:00:00"),
				"to_datetime": at(self.day, "11:00:00"),
			}
		).insert(ignore_permissions=True)
		self.assertEqual(len(booking.generate_slots(self.vet, "General Consult", self.day)), 4)


class TestHolds(IntegrationTestCase):
	def setUp(self):
		self.vet = make_bookable_vet()
		self.day = booking_day()
		self.owner = make_owner()
		self.pet = make_pet(self.owner)

	def hold(self, owner=None, time="09:00:00"):
		owner = owner or self.owner
		pet = self.pet if owner is self.owner else make_pet(owner)
		return booking.create_hold(
			owner.name, self.vet.name, "General Consult", at(self.day, time), pet=pet.name
		)

	def test_hold_is_priced_and_expires(self):
		doc = self.hold()
		self.assertEqual(doc.status, "Pending Payment")
		self.assertEqual((doc.fee, doc.platform_fee, doc.vet_share), (10000, 1500, 8500))
		self.assertGreater(get_datetime(doc.hold_expires_at), now_datetime())

	def test_taken_slot_is_hidden_and_rejected(self):
		self.hold()
		starts = [s for s, _end in booking.generate_slots(self.vet, "General Consult", self.day)]
		self.assertNotIn(at(self.day, "09:00:00"), starts)
		with self.assertRaises(booking.SlotUnavailable):
			self.hold(owner=make_owner())

	def test_overlap_with_different_duration_is_rejected(self):
		self.hold()  # 09:00-09:30
		with self.assertRaises(booking.SlotUnavailable):
			booking.create_hold(make_owner().name, self.vet.name, "General Advice", at(self.day, "09:15:00"))

	def test_owner_hold_cap(self):
		self.hold(time="09:00:00")
		self.hold(time="10:00:00")
		with self.assertRaises(frappe.ValidationError):
			self.hold(time="11:00:00")

	def test_pet_must_belong_to_owner(self):
		stranger_pet = make_pet(make_owner())
		with self.assertRaises(frappe.ValidationError):
			booking.create_hold(
				self.owner.name,
				self.vet.name,
				"General Consult",
				at(self.day, "09:00:00"),
				pet=stranger_pet.name,
			)

	def test_expired_hold_frees_the_slot(self):
		doc = self.hold()
		frappe.db.set_value(TC, doc.name, "hold_expires_at", add_to_date(now_datetime(), minutes=-1))
		self.assertIn(doc.name, booking.expire_holds())
		self.assertEqual(frappe.db.get_value(TC, doc.name, "status"), "Expired")
		self.hold(owner=make_owner())  # same slot is bookable again


class TestCancelAndReschedule(IntegrationTestCase):
	def setUp(self):
		self.vet = make_bookable_vet()
		self.day = booking_day()
		owner = make_owner()
		pet = make_pet(owner)
		self.doc = booking.create_hold(
			owner.name, self.vet.name, "General Consult", at(self.day, "09:00:00"), pet=pet.name
		)
		frappe.db.set_value(TC, self.doc.name, {"status": "Confirmed", "payment_status": "Paid"})

	def move_start_to(self, minutes_from_now):
		start = add_to_date(now_datetime(), minutes=minutes_from_now)
		frappe.db.set_value(
			TC, self.doc.name, {"scheduled_start": start, "scheduled_end": add_to_date(start, minutes=30)}
		)

	def test_early_owner_cancel_is_refunded(self):
		self.assertTrue(booking.cancel(self.doc.name, "Owner")["refund"])
		self.assertEqual(
			frappe.db.get_value(TC, self.doc.name, ["status", "refund_status"]), ("Cancelled", "Due")
		)

	def test_late_owner_cancel_pays_the_vet(self):
		self.move_start_to(180)
		self.assertFalse(booking.cancel(self.doc.name, "Owner")["refund"])
		self.assertEqual(frappe.db.get_value(TC, self.doc.name, "payout_status"), "Due")

	def test_vet_cancel_is_always_refunded(self):
		self.move_start_to(180)
		self.assertTrue(booking.cancel(self.doc.name, "Vet", "Emergency surgery")["refund"])
		self.assertEqual(frappe.db.get_value(TC, self.doc.name, "payout_status"), "Withheld")

	def test_one_free_late_reschedule(self):
		self.move_start_to(180)
		booking.reschedule(self.doc.name, at(self.day, "10:00:00"))
		self.move_start_to(180)
		with self.assertRaises(frappe.ValidationError):
			booking.reschedule(self.doc.name, at(self.day, "11:00:00"))

	def test_no_reschedule_in_the_last_hour(self):
		self.move_start_to(30)
		with self.assertRaises(frappe.ValidationError):
			booking.reschedule(self.doc.name, at(self.day, "10:00:00"))


def _hold_in_thread(site, sites_path, args, barrier, results):
	frappe.init(site=site, sites_path=sites_path)
	frappe.connect()
	try:
		barrier.wait(timeout=30)
		doc = booking.create_hold(*args)
		frappe.db.commit()  # nosemgrep -- each thread is its own request/transaction
		results.append(("ok", doc.name))
	except frappe.ValidationError as e:
		frappe.db.rollback()
		results.append(("error", str(e)))
	finally:
		frappe.destroy()


class TestConcurrentHolds(IntegrationTestCase):
	def test_two_simultaneous_holds_for_one_slot(self):
		vet = make_bookable_vet()
		day = booking_day()
		owners = [make_owner() for _i in range(2)]
		pets = [make_pet(o) for o in owners]
		frappe.db.commit()  # nosemgrep -- threads use separate connections and must see these rows

		results, barrier = [], threading.Barrier(2)
		threads = [
			threading.Thread(
				target=_hold_in_thread,
				args=(
					frappe.local.site,
					frappe.local.sites_path,
					(owner.name, vet.name, "General Consult", at(day, "09:00:00"), pet.name),
					barrier,
					results,
				),
			)
			for owner, pet in zip(owners, pets, strict=True)
		]
		try:
			for t in threads:
				t.start()
			for t in threads:
				t.join(timeout=60)
			self.assertEqual(sorted(r[0] for r in results), ["error", "ok"], results)
		finally:
			frappe.db.delete(TC, {"vet": vet.name})
			frappe.db.commit()  # nosemgrep -- clean up committed race-test rows
