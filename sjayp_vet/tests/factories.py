import frappe
from frappe.utils import add_days, get_datetime, today

from sjayp_vet.api.auth import create_pet_owner
from sjayp_vet.constants import WEEKDAYS

PASSWORD = "Sjayp!Vet-Test-2026"


def unique_email(prefix):
	return f"{prefix}.{frappe.generate_hash(length=8)}@sjaypvet.test"


def make_owner():
	return create_pet_owner(unique_email("owner"), "Test Owner", "0803 123 4567", PASSWORD, consent=1)


def make_pet(owner, species="Dog", breed="Boerboel (Dog)"):
	return frappe.get_doc(
		{"doctype": "Pet", "pet_owner": owner.name, "pet_name": "Rex", "species": species, "breed": breed}
	).insert(ignore_permissions=True)


def make_bookable_vet(start="09:00:00", end="12:00:00", species=("Dog",)):
	email = unique_email("vet")
	frappe.get_doc(
		{
			"doctype": "User",
			"email": email,
			"first_name": "Vet",
			"send_welcome_email": 0,
			"roles": [{"role": "Veterinarian"}],
		}
	).insert(ignore_permissions=True)
	return frappe.get_doc(
		{
			"doctype": "Veterinarian",
			"user": email,
			"full_name": "Dr Test",
			"phone": "0803 123 4567",
			"verification_status": "Approved",
			"paystack_recipient_code": "RCP_test",
			"google_status": "Connected",
			"licence_expiry": add_days(today(), 365),
			"is_accepting_bookings": 1,
			"species_treated": [{"species": s} for s in species],
			"fees": [
				{"consultation_type": "General Consult", "fee": 10000},
				{"consultation_type": "Follow-up", "fee": 5000},
				{"consultation_type": "General Advice", "fee": 3000},
			],
			"availability": [{"weekday": d, "start_time": start, "end_time": end} for d in WEEKDAYS],
		}
	).insert(ignore_permissions=True)


def booking_day(days_ahead=2):
	return add_days(today(), days_ahead)


def at(day, time_str):
	return get_datetime(f"{day} {time_str}")


def connect_google(vet):
	from sjayp_vet import meet
	from sjayp_vet.integrations import google

	meet.save_connection(vet.name, "vet.calendar@gmail.com", "refresh-token", google.SCOPES)


def consult_in_progress(vet, owner, pet=None, consultation_type="General Consult", time="09:00:00"):
	from sjayp_vet import booking

	doc = booking.create_hold(
		owner.name, vet.name, consultation_type, at(booking_day(), time), pet=pet.name if pet else None
	)
	frappe.db.set_value("Teleconsultation", doc.name, {"status": "In Progress", "payment_status": "Paid"})
	return doc.name
