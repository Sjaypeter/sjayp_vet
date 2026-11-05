import frappe
from frappe import _
from frappe.rate_limiter import rate_limit
from frappe.utils import cint, now_datetime

from sjayp_vet import booking, meet


@frappe.whitelist(methods=["POST"])
@rate_limit(limit=60, seconds=60 * 60)
def join(consult: str):
	doc = frappe.get_doc("Teleconsultation", consult)
	owner_user = frappe.db.get_value("Pet Owner", doc.pet_owner, "user")
	vet_user = frappe.db.get_value("Veterinarian", doc.vet, "user")
	user = frappe.session.user
	if user not in (owner_user, vet_user):
		frappe.throw(_("Not permitted."), frappe.PermissionError)
	if not meet.can_join(doc):
		frappe.throw(
			_("You can join from {0} minutes before the start time.").format(
				cint(booking.settings().join_window_minutes)
			)
		)
	if not doc.meet_url:
		frappe.throw(_("The video link is still being prepared. Please try again in a minute."))
	joined_field = "owner_joined_at" if user == owner_user else "vet_joined_at"
	if not doc.get(joined_field):
		frappe.db.set_value("Teleconsultation", consult, joined_field, now_datetime())
	return {"meet_url": doc.meet_url}
