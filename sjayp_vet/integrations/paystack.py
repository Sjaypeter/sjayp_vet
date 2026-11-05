"""Thin Paystack client. Amounts are integer kobo; the secret key lives in Paystack Settings."""

import hashlib
import hmac
from urllib.parse import quote

import frappe
import requests
from frappe import _
from frappe.utils import cint, flt

BASE_URL = "https://api.paystack.co"
TIMEOUT_SECONDS = 20


class PaystackError(frappe.ValidationError):
	pass


def to_kobo(amount):
	return round(flt(amount) * 100)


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


def valid_signature(raw_body, signature):
	if not signature:
		return False
	expected = hmac.new(_secret_key().encode(), raw_body, hashlib.sha512).hexdigest()
	return hmac.compare_digest(expected, signature)


# ---------- banks and recipients ----------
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


# ---------- transactions and refunds ----------
def initialize_transaction(email, amount_kobo, reference, callback_url, metadata):
	return request(
		"POST",
		"/transaction/initialize",
		json={
			"email": email,
			"amount": amount_kobo,
			"currency": "NGN",
			"reference": reference,
			"callback_url": callback_url,
			"metadata": metadata,
		},
	)


def verify_transaction(reference):
	return request("GET", f"/transaction/verify/{quote(reference)}")


def list_transactions(start, end):
	page, transactions = 1, []
	while True:
		body = request(
			"GET",
			"/transaction",
			full=True,
			params={"from": start, "to": end, "status": "success", "perPage": 100, "page": page},
		)
		transactions += body["data"]
		if page >= cint((body.get("meta") or {}).get("pageCount") or 1):
			return transactions
		page += 1


def create_refund(reference, amount_kobo):
	return request("POST", "/refund", json={"transaction": reference, "amount": amount_kobo})
