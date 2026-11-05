import frappe
from frappe import _

from sjayp_vet import meet
from sjayp_vet.integrations import google
from sjayp_vet.permissions import vet_of

STATE_KEY = "sjayp_vet:google_state:{}"


def _redirect(location):
	frappe.local.response["type"] = "redirect"
	frappe.local.response["location"] = location


@frappe.whitelist()
def authorize():
	"""Start the Google OAuth flow for the logged-in vet."""
	if not vet_of():
		frappe.throw(_("Only vets can connect a Google Calendar."), frappe.PermissionError)
	state = frappe.generate_hash(length=32)
	frappe.cache.set_value(STATE_KEY.format(state), frappe.session.user, expires_in_sec=600)
	_redirect(google.authorization_url(state))


@frappe.whitelist()
def callback(code: str | None = None, state: str | None = None, error: str | None = None):
	"""Google redirects here after consent."""
	expected_user = frappe.cache.get_value(STATE_KEY.format(state)) if state else None
	if state:
		frappe.cache.delete_value(STATE_KEY.format(state))
	vet = vet_of()
	if not vet or expected_user != frappe.session.user:
		frappe.throw(_("This Google sign-in link has expired. Please start again."), frappe.PermissionError)
	if error or not code:
		_redirect(f"/app/veterinarian/{vet}?google=cancelled")
		return

	tokens = google.exchange_code(code)
	if "calendar.events" not in (tokens.get("scope") or ""):
		frappe.throw(_("Please allow Google Calendar access so we can create your Meet links."))
	if not tokens.get("refresh_token"):
		frappe.throw(_("Google didn't return offline access. Please try connecting again."))
	meet.save_connection(
		vet, google.userinfo_email(tokens["access_token"]), tokens["refresh_token"], tokens.get("scope")
	)
	frappe.db.commit()  # nosemgrep -- GET callback from Google; Frappe does not auto-commit GET requests
	_redirect(f"/app/veterinarian/{vet}?google=connected")
