"""Thin Paystack client. Amounts are integer kobo; the secret key lives in Paystack Settings."""

import frappe
import requests
from frappe import _

BASE_URL = "https://api.paystack.co"
TIMEOUT_SECONDS = 20


class PaystackError(frappe.ValidationError):
	pass


def _secret_key():
	settings = frappe.get_cached_doc("Paystack Settings")
	if not settings.enabled:
		frappe.throw(
			_("Paystack is not enabled. Ask an admin to configure Paystack Settings."), PaystackError
		)
	key = settings.get_password("secret_key", raise_exception=False)
	if not key:
		frappe.throw(_("Paystack secret key is missing in Paystack Settings."), PaystackError)
	return key


def request(method, path, full=False, **kwargs):
	response = requests.request(
		method,
		f"{BASE_URL}{path}",
		headers={"Authorization": f"Bearer {_secret_key()}"},
		timeout=TIMEOUT_SECONDS,
		**kwargs,
	)
	try:
		body = response.json()
	except ValueError:
		body = {}
	if response.status_code >= 400 or not body.get("status"):
		frappe.log_error(
			title=f"Paystack {method} {path} failed",
			message=frappe.as_json({"http_status": response.status_code, "body": body}),
		)
		frappe.throw(body.get("message") or _("Paystack request failed. Try again shortly."), PaystackError)
	return body if full else body["data"]


def list_banks():
	banks, cursor = [], None
	while True:
		params = {"country": "nigeria", "currency": "NGN", "use_cursor": "true", "perPage": 100}
		if cursor:
			params["next"] = cursor
		body = request("GET", "/bank", full=True, params=params)
		banks += [{"name": b["name"], "code": b["code"]} for b in body["data"] if b.get("active", True)]
		cursor = (body.get("meta") or {}).get("next")
		if not cursor:
			return banks


def resolve_account(account_number, bank_code):
	data = request("GET", "/bank/resolve", params={"account_number": account_number, "bank_code": bank_code})
	return data["account_name"]


def create_recipient(account_name, account_number, bank_code):
	data = request(
		"POST",
		"/transferrecipient",
		json={
			"type": "nuban",
			"name": account_name,
			"account_number": account_number,
			"bank_code": bank_code,
			"currency": "NGN",
		},
	)
	return data["recipient_code"]
