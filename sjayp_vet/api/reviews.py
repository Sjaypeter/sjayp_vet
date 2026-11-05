import frappe
from frappe.rate_limiter import rate_limit

from sjayp_vet import reviews
from sjayp_vet.api.pets import _current_owner as current_owner


@frappe.whitelist(methods=["POST"])
@rate_limit(limit=20, seconds=60 * 60)
def submit(consult: str, rating: int, comment: str | None = None):
	return reviews.submit(current_owner(), consult, rating, comment)


# Security review: public and read-only. Returns published reviews of approved vets with
# the reviewer's first name only; no ids, emails or consult details.
@frappe.whitelist(allow_guest=True)  # nosemgrep
def vet_reviews(vet: str):
	return reviews.public_reviews(vet)
