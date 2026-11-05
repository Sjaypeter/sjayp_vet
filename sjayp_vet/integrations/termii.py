"""Termii SMS (A15). Does nothing until Termii Settings is enabled and complete."""

import frappe
import requests

DEFAULT_BASE_URL = "https://v3.api.termii.com"
TIMEOUT = 15
MAX_LENGTH = 300


class TermiiError(Exception):
	pass


def config():
	settings = frappe.get_cached_doc("Termii Settings")
	if not settings.get("enabled"):
		return None
	api_key = settings.get_password("api_key", raise_exception=False)
	if not (api_key and settings.get("sender_id")):
		return None
	return frappe._dict(
		api_key=api_key,
		sender_id=settings.sender_id,
		base_url=(settings.get("base_url") or DEFAULT_BASE_URL).rstrip("/"),
		channel=settings.get("channel") or "generic",
	)


def to_msisdn(phone):
	"""Termii expects 234XXXXXXXXXX."""
	digits = "".join(ch for ch in str(phone or "") if ch.isdigit())
	if digits.startswith("0") and len(digits) == 11:
		digits = "234" + digits[1:]
	return digits if len(digits) == 13 and digits.startswith("234") else None


def send_sms(to, message):
	cfg = config()
	msisdn = to_msisdn(to)
	if not cfg or not msisdn:
		return None
	response = requests.post(
		f"{cfg.base_url}/api/sms/send",
		json={
			"api_key": cfg.api_key,
			"to": msisdn,
			"from": cfg.sender_id,
			"sms": message[:MAX_LENGTH],
			"type": "plain",
			"channel": cfg.channel,
		},
		timeout=TIMEOUT,
	)
	try:
		body = response.json()
	except ValueError:
		body = {}
	if response.status_code >= 400 or not body.get("message_id"):
		raise TermiiError(body.get("message") or response.text[:200])
	return body["message_id"]


def send_sms_job(to, message):
	try:
		send_sms(to, message)
	except (TermiiError, requests.RequestException):
		frappe.log_error(title="Termii SMS failed")
