import frappe
from frappe.rate_limiter import rate_limit

from sjayp_vet import chat


@frappe.whitelist(methods=["POST"])
def messages(consult: str, since: str | None = None):
	"""POST because reading also marks the other party's messages as read."""
	return chat.list_messages(consult, since)


@frappe.whitelist(methods=["POST"])
@rate_limit(limit=120, seconds=60 * 60)
def send(consult: str, body: str | None = None, attachment: str | None = None):
	return chat.send(consult, body, attachment)
