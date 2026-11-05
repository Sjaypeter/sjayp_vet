import re

import frappe
from frappe import _


def normalize_ng_phone(value):
	"""Return a Nigerian number as +234XXXXXXXXXX, or raise."""
	digits = re.sub(r"\D", "", value or "")
	if digits.startswith("234") and len(digits) == 13:
		return f"+{digits}"
	if digits.startswith("0") and len(digits) == 11:
		return f"+234{digits[1:]}"
	if len(digits) == 10:
		return f"+234{digits}"
	frappe.throw(_("Enter a valid Nigerian phone number, e.g. 0803 123 4567."))
