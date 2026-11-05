"""Minimal Google OAuth + Calendar client using requests (no extra dependencies)."""

from urllib.parse import urlencode

import frappe
import requests
from frappe import _
from frappe.utils import get_url

AUTH_URL = "https://accounts.google.com/o/oauth2/v2/auth"
TOKEN_URL = "https://oauth2.googleapis.com/token"
USERINFO_URL = "https://openidconnect.googleapis.com/v1/userinfo"
EVENTS_URL = "https://www.googleapis.com/calendar/v3/calendars/primary/events"
SCOPES = "openid email https://www.googleapis.com/auth/calendar.events"
CALLBACK_PATH = "/api/method/sjayp_vet.api.google.callback"
TIMEOUT_SECONDS = 20


class GoogleError(frappe.ValidationError):
	pass


class GoogleAuthError(GoogleError):
	"""The vet's authorisation is no longer valid; they must reconnect."""


def _client():
	settings = frappe.get_cached_doc("Google OAuth Settings")
	secret = settings.get_password("client_secret", raise_exception=False)
	if not (settings.enabled and settings.client_id and secret):
		frappe.throw(
			_("Google sign-in is not configured. Ask an admin to fill Google OAuth Settings."), GoogleError
		)
	return settings.client_id, secret


def redirect_uri():
	return get_url(CALLBACK_PATH)


def authorization_url(state):
	client_id, _secret = _client()
	params = {
		"client_id": client_id,
		"redirect_uri": redirect_uri(),
		"response_type": "code",
		"scope": SCOPES,
		"access_type": "offline",
		"prompt": "consent",
		"include_granted_scopes": "true",
		"state": state,
	}
	return f"{AUTH_URL}?{urlencode(params)}"


def _post_token(data):
	response = requests.post(TOKEN_URL, data=data, timeout=TIMEOUT_SECONDS)
	try:
		body = response.json()
	except ValueError:
		body = {}
	if response.status_code == 200:
		return body
	frappe.log_error(
		title="Google token request failed",
		message=frappe.as_json({"http_status": response.status_code, "error": body.get("error")}),
	)
	error_class = (
		GoogleAuthError if body.get("error") in ("invalid_grant", "unauthorized_client") else GoogleError
	)
	frappe.throw(body.get("error_description") or _("Google sign-in failed."), error_class)


def exchange_code(code):
	client_id, secret = _client()
	return _post_token(
		{
			"code": code,
			"client_id": client_id,
			"client_secret": secret,
			"redirect_uri": redirect_uri(),
			"grant_type": "authorization_code",
		}
	)


def refresh_access_token(refresh_token):
	client_id, secret = _client()
	return _post_token(
		{
			"client_id": client_id,
			"client_secret": secret,
			"refresh_token": refresh_token,
			"grant_type": "refresh_token",
		}
	)


def userinfo_email(access_token):
	response = requests.get(
		USERINFO_URL, headers={"Authorization": f"Bearer {access_token}"}, timeout=TIMEOUT_SECONDS
	)
	if response.status_code != 200:
		frappe.throw(_("Could not read the Google account email."), GoogleError)
	return response.json().get("email")


def calendar(method, access_token, path="", **kwargs):
	"""Call the vet's primary calendar events endpoint. Callers interpret status codes."""
	response = requests.request(
		method,
		f"{EVENTS_URL}{path}",
		headers={"Authorization": f"Bearer {access_token}"},
		timeout=TIMEOUT_SECONDS,
		**kwargs,
	)
	if response.status_code == 401:
		frappe.throw(_("Google rejected the vet's authorisation."), GoogleAuthError)
	return response
