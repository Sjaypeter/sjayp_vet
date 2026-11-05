import frappe
from frappe import _
from frappe.rate_limiter import rate_limit
from frappe.utils import cint, now_datetime, validate_email_address


def _require_consent(consent):
	if not cint(consent):
		frappe.throw(_("You must accept the terms and the data-protection notice to sign up."))


def _create_user(email, full_name, password, role):
	email = validate_email_address((email or "").strip().lower(), throw=True)
	full_name = (full_name or "").strip()
	if not full_name:
		frappe.throw(_("Full name is required."))
	if len(password or "") < 8:
		frappe.throw(_("Use a password of at least 8 characters."))
	if frappe.db.exists("User", email):
		frappe.throw(_("An account with this email already exists. Please log in."))

	first_name, _sep, last_name = full_name.partition(" ")
	return frappe.get_doc(
		{
			"doctype": "User",
			"email": email,
			"first_name": first_name,
			"last_name": last_name,
			"send_welcome_email": 0,
			"new_password": password,
			"roles": [{"role": role}],
		}
	).insert(ignore_permissions=True)


def create_pet_owner(email, full_name, phone, password, state=None, consent=False):
	"""Website User with the Pet Owner role, plus its Pet Owner record."""
	_require_consent(consent)
	user = _create_user(email, full_name, password, "Pet Owner")
	return frappe.get_doc(
		{
			"doctype": "Pet Owner",
			"user": user.name,
			"full_name": full_name.strip(),
			"phone": phone,
			"state": state,
			"ndpa_consent_at": now_datetime(),
		}
	).insert(ignore_permissions=True)


def create_vet_applicant(email, full_name, phone, password, consent=False):
	"""Website User with the Vet Applicant role, plus a Draft Veterinarian record."""
	_require_consent(consent)
	user = _create_user(email, full_name, password, "Vet Applicant")
	return frappe.get_doc(
		{
			"doctype": "Veterinarian",
			"user": user.name,
			"full_name": full_name.strip(),
			"phone": phone,
			"terms_accepted_at": now_datetime(),
		}
	).insert(ignore_permissions=True)


# Security review: public signup must be guest-accessible. It is POST-only, rate-limited
# (5/hour per IP), consent-gated, and only ever creates a Website User with the Pet Owner role.
@frappe.whitelist(allow_guest=True, methods=["POST"])  # nosemgrep
@rate_limit(limit=5, seconds=60 * 60)
def signup_owner(
	email: str,
	full_name: str,
	phone: str,
	password: str,
	state: str | None = None,
	consent: int = 0,
):
	owner = create_pet_owner(email, full_name, phone, password, state, consent)
	return {"user": owner.user, "pet_owner": owner.name}


# Security review: vet signup must be guest-accessible. It is POST-only, rate-limited
# (5/hour per IP), consent-gated, and only creates a Website User with the Vet Applicant
# role. Desk access is granted only when a Verifier approves the application.
@frappe.whitelist(allow_guest=True, methods=["POST"])  # nosemgrep
@rate_limit(limit=5, seconds=60 * 60)
def signup_vet(email: str, full_name: str, phone: str, password: str, consent: int = 0):
	vet = create_vet_applicant(email, full_name, phone, password, consent)
	return {"user": vet.user, "veterinarian": vet.name}
