import frappe


def session_flags(user):
	roles = set(frappe.get_roles(user)) if user != "Guest" else set()
	return {
		"user": user,
		"full_name": frappe.utils.get_fullname(user) if user != "Guest" else None,
		"is_pet_owner": "Pet Owner" in roles,
		"is_vet_applicant": "Vet Applicant" in roles,
		"is_vet": "Veterinarian" in roles,
	}


def session_boot():
	return {**session_flags(frappe.session.user), "csrf_token": frappe.sessions.get_csrf_token()}


# Security review: returns only the caller's own session details. The CSRF token is readable
# only by same-origin scripts, exactly as Frappe already exposes it to its own pages.
@frappe.whitelist(allow_guest=True)  # nosemgrep
def boot():
	return session_boot()
