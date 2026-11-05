import frappe
from frappe.rate_limiter import rate_limit

from sjayp_vet import privacy
from sjayp_vet.api.pets import _current_owner as current_owner


@frappe.whitelist(methods=["POST"])
@rate_limit(limit=5, seconds=60 * 60)
def export_my_data():
	return privacy.export(current_owner())


@frappe.whitelist()
def deletion_status():
	return privacy.deletion_status(current_owner())


@frappe.whitelist(methods=["POST"])
@rate_limit(limit=3, seconds=24 * 60 * 60)
def request_deletion():
	return privacy.request_deletion(current_owner())
