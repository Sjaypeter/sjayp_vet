"""Google Calendar events with Meet links, created in each vet's own calendar.

Event ids are derived from the consult name, so a retried create can't duplicate events.
"""

import hashlib
import time

import frappe
import requests
from frappe import _
from frappe.utils import add_to_date, cint, get_datetime, get_system_timezone, get_url, now_datetime

from sjayp_vet import booking
from sjayp_vet.integrations import google

JOINABLE_STATUSES = ("Confirmed", "In Progress")
RETRY_STATUSES = ("Not Created", "Pending", "Failed")


def event_id(consult):
	# Google event ids allow a-v and 0-9; a hex digest with an "sjv" prefix fits.
	return "sjv" + hashlib.sha256(consult.encode()).hexdigest()[:40]


# ---------- vet connection ----------
def save_connection(vet, google_email, refresh_token, scope):
	name = frappe.db.get_value("Vet Google Connection", {"vet": vet})
	doc = frappe.get_doc("Vet Google Connection", name) if name else frappe.new_doc("Vet Google Connection")
	doc.update(
		{
			"vet": vet,
			"google_email": google_email,
			"refresh_token": refresh_token,
			"scope": scope,
			"status": "Connected",
			"connected_on": now_datetime(),
			"last_error": None,
		}
	)
	doc.save(ignore_permissions=True)
	frappe.db.set_value("Veterinarian", vet, "google_status", "Connected")


def mark_disconnected(vet, reason):
	name = frappe.db.get_value("Vet Google Connection", {"vet": vet})
	if name:
		frappe.db.set_value("Vet Google Connection", name, {"status": "Expired", "last_error": reason[:500]})
	frappe.db.set_value("Veterinarian", vet, {"google_status": "Expired", "is_accepting_bookings": 0})


def access_token_for(vet):
	name = frappe.db.get_value("Vet Google Connection", {"vet": vet, "status": "Connected"})
	if not name:
		frappe.throw(_("The vet's Google account is not connected."), google.GoogleAuthError)
	connection = frappe.get_doc("Vet Google Connection", name)
	return google.refresh_access_token(connection.get_password("refresh_token"))["access_token"]


# ---------- events ----------
def _event_body(doc, eid):
	timezone = get_system_timezone()
	pet_name = frappe.db.get_value("Pet", doc.pet, "pet_name") if doc.pet else None
	return {
		"id": eid,
		"summary": _("Sjayp Vet consultation") + (f": {pet_name}" if pet_name else ""),
		"description": _("Consultation {0}. Open your Sjayp Vet account to join: {1}").format(
			doc.name, get_url("/vet")
		),
		"start": {"dateTime": get_datetime(doc.scheduled_start).isoformat(), "timeZone": timezone},
		"end": {"dateTime": get_datetime(doc.scheduled_end).isoformat(), "timeZone": timezone},
		"attendees": [{"email": frappe.db.get_value("Pet Owner", doc.pet_owner, "user")}],
		"guestsCanInviteOthers": False,
		"conferenceData": {
			"createRequest": {"requestId": eid, "conferenceSolutionKey": {"type": "hangoutsMeet"}}
		},
	}


def _raise_for(response, action):
	if response.status_code >= 400:
		frappe.log_error(title=f"Google Calendar {action} failed", message=response.text[:2000])
		frappe.throw(_("Google Calendar error ({0}).").format(response.status_code), google.GoogleError)


def _get_or_create_event(token, doc):
	eid = event_id(doc.name)
	response = google.calendar(
		"POST", token, params={"conferenceDataVersion": 1, "sendUpdates": "all"}, json=_event_body(doc, eid)
	)
	if response.status_code == 409:  # created on an earlier attempt
		response = google.calendar("GET", token, f"/{eid}")
	_raise_for(response, "create")
	return response.json()


def _wait_for_link(token, event):
	for _attempt in range(3):
		if event.get("hangoutLink"):
			return event["hangoutLink"]
		status = (((event.get("conferenceData") or {}).get("createRequest") or {}).get("status") or {}).get(
			"statusCode"
		)
		if status == "failure":
			frappe.throw(_("Google could not create a Meet link."), google.GoogleError)
		time.sleep(2)
		event = google.calendar("GET", token, f"/{event['id']}").json()
	return event.get("hangoutLink")


def _meet_failed(doc, error):
	doc.update({"meet_status": "Failed", "meet_error": error[:500]})
	doc.save(ignore_permissions=True)


def ensure_meet(consult):
	"""Create (or recover) the Meet link for a confirmed consult. Safe to call repeatedly."""
	doc = frappe.get_doc("Teleconsultation", consult, for_update=True)
	if doc.status not in JOINABLE_STATUSES:
		return None
	if doc.meet_status == "Created" and doc.meet_url:
		return doc.meet_url
	try:
		token = access_token_for(doc.vet)
		event = _get_or_create_event(token, doc)
		link = _wait_for_link(token, event)
	except google.GoogleAuthError as e:
		mark_disconnected(doc.vet, str(e))
		_meet_failed(doc, str(e))
		return None
	except (google.GoogleError, requests.RequestException) as e:
		_meet_failed(doc, str(e))
		return None

	doc.update(
		{
			"calendar_event_id": event["id"],
			"meet_url": link,
			"meet_status": "Created" if link else "Pending",
			"meet_error": None,
		}
	)
	doc.save(ignore_permissions=True)
	return link


def move_meet(consult):
	doc = frappe.get_doc("Teleconsultation", consult)
	if not doc.calendar_event_id:
		ensure_meet(consult)
		return
	try:
		body = _event_body(doc, doc.calendar_event_id)
		response = google.calendar(
			"PATCH",
			access_token_for(doc.vet),
			f"/{doc.calendar_event_id}",
			params={"sendUpdates": "all"},
			json={"start": body["start"], "end": body["end"]},
		)
		_raise_for(response, "update")
	except (google.GoogleError, requests.RequestException) as e:
		frappe.log_error(title=f"Could not move Meet for {consult}", message=str(e))


def delete_meet(consult):
	doc = frappe.get_doc("Teleconsultation", consult)
	if not doc.calendar_event_id:
		return
	try:
		response = google.calendar(
			"DELETE", access_token_for(doc.vet), f"/{doc.calendar_event_id}", params={"sendUpdates": "all"}
		)
		if response.status_code not in (404, 410):
			_raise_for(response, "delete")
	except (google.GoogleError, requests.RequestException) as e:
		frappe.log_error(title=f"Could not delete Meet for {consult}", message=str(e))


# ---------- joining ----------
def can_join(doc):
	window = cint(booking.settings().join_window_minutes)
	now = now_datetime()
	return doc.status in JOINABLE_STATUSES and add_to_date(
		get_datetime(doc.scheduled_start), minutes=-window
	) <= now <= get_datetime(doc.scheduled_end)


# ---------- safety net (A11) ----------
def retry_missing_meet_links():
	now = now_datetime()
	alert_from = add_to_date(now, minutes=10)
	consults = frappe.get_all(
		"Teleconsultation",
		filters={"status": "Confirmed", "meet_status": ["in", RETRY_STATUSES]},
		fields=["name", "scheduled_start", "meet_alerted"],
	)
	for row in consults:
		start = get_datetime(row.scheduled_start)
		if start <= now:
			booking.cancel(row.name, "System", _("The video link could not be created in time."))
			continue
		if ensure_meet(row.name):
			continue
		if start <= alert_from and not row.meet_alerted:
			frappe.log_error(
				title=f"Meet link missing for {row.name}",
				message=_("Consult starts at {0} and still has no Meet link.").format(start),
			)
			frappe.db.set_value("Teleconsultation", row.name, "meet_alerted", 1)
