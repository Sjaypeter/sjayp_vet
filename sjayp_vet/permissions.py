"""Row-level access.

Query conditions filter list views and get_list. has_permission hooks can only deny
access, so they return an explicit False whenever the record isn't the user's.
"""

import frappe

STAFF_ROLES = {"System Manager", "Platform Admin", "Vet Verifier"}
DENY_ALL = "1=0"
VET_VISIBLE = "`status` not in ('Pending Payment', 'Expired')"


def is_staff(user=None):
	user = user or frappe.session.user
	return user == "Administrator" or bool(STAFF_ROLES & set(frappe.get_roles(user)))


def owner_of(user=None):
	return frappe.db.get_value("Pet Owner", {"user": user or frappe.session.user}, "name")


def vet_of(user=None):
	return frappe.db.get_value("Veterinarian", {"user": user or frappe.session.user}, "name")


def _vet_has_consult_with(vet, **filters):
	return bool(
		vet
		and frappe.db.exists(
			"Teleconsultation", {"vet": vet, "status": ["not in", ["Pending Payment", "Expired"]], **filters}
		)
	)


def _vet_subquery(column, vet):
	return (
		f"(select `{column}` from `tabTeleconsultation` "
		f"where `vet` = {frappe.db.escape(vet)} and {VET_VISIBLE})"
	)


def _own_vet_query(doctype, user):
	"""Staff see all; a vet sees rows where `vet` is them; everyone else sees nothing."""
	user = user or frappe.session.user
	if is_staff(user):
		return ""
	vet = vet_of(user)
	return f"`tab{doctype}`.`vet` = {frappe.db.escape(vet)}" if vet else DENY_ALL


def _own_vet_has_permission(doc, user):
	user = user or frappe.session.user
	if is_staff(user):
		return True
	vet = vet_of(user)
	return bool(vet) and doc.vet == vet


# ---------- Pet Owner ----------
def pet_owner_query(user=None):
	user = user or frappe.session.user
	if is_staff(user):
		return ""
	conditions = [f"`tabPet Owner`.`user` = {frappe.db.escape(user)}"]
	vet = vet_of(user)
	if vet:
		conditions.append(f"`tabPet Owner`.`name` in {_vet_subquery('pet_owner', vet)}")
	return "(" + " or ".join(conditions) + ")"


def pet_owner_has_permission(doc, ptype=None, user=None, debug=False):
	user = user or frappe.session.user
	return is_staff(user) or doc.user == user or _vet_has_consult_with(vet_of(user), pet_owner=doc.name)


# ---------- Pet ----------
def pet_query(user=None):
	user = user or frappe.session.user
	if is_staff(user):
		return ""
	conditions = []
	owner, vet = owner_of(user), vet_of(user)
	if owner:
		conditions.append(f"`tabPet`.`pet_owner` = {frappe.db.escape(owner)}")
	if vet:
		conditions.append(f"`tabPet`.`name` in {_vet_subquery('pet', vet)}")
	return "(" + " or ".join(conditions) + ")" if conditions else DENY_ALL


def pet_has_permission(doc, ptype=None, user=None, debug=False):
	user = user or frappe.session.user
	if is_staff(user):
		return True
	owner = owner_of(user)
	return (bool(owner) and doc.pet_owner == owner) or _vet_has_consult_with(vet_of(user), pet=doc.name)


# ---------- Veterinarian ----------
def veterinarian_query(user=None):
	user = user or frappe.session.user
	if is_staff(user):
		return ""
	return f"`tabVeterinarian`.`user` = {frappe.db.escape(user)}"


def veterinarian_has_permission(doc, ptype=None, user=None, debug=False):
	user = user or frappe.session.user
	return is_staff(user) or doc.user == user


# ---------- Vet Time Off ----------
def vet_time_off_query(user=None):
	return _own_vet_query("Vet Time Off", user)


def vet_time_off_has_permission(doc, ptype=None, user=None, debug=False):
	return _own_vet_has_permission(doc, user)


# ---------- Teleconsultation ----------
def teleconsultation_query(user=None):
	user = user or frappe.session.user
	if is_staff(user):
		return ""
	conditions = []
	owner, vet = owner_of(user), vet_of(user)
	if owner:
		conditions.append(f"`tabTeleconsultation`.`pet_owner` = {frappe.db.escape(owner)}")
	if vet:
		conditions.append(f"`tabTeleconsultation`.`vet` = {frappe.db.escape(vet)}")
	return "(" + " or ".join(conditions) + ")" if conditions else DENY_ALL


def teleconsultation_has_permission(doc, ptype=None, user=None, debug=False):
	user = user or frappe.session.user
	if is_staff(user):
		return True
	owner, vet = owner_of(user), vet_of(user)
	return (bool(owner) and doc.pet_owner == owner) or (bool(vet) and doc.vet == vet)


# ---------- Vet Google Connection ----------
def vet_google_connection_query(user=None):
	return _own_vet_query("Vet Google Connection", user)


def vet_google_connection_has_permission(doc, ptype=None, user=None, debug=False):
	return _own_vet_has_permission(doc, user)


# ---------- Clinical records (Consult Note, Vet Prescription, Referral) ----------
def _clinical_query(doctype, user):
	user = user or frappe.session.user
	if is_staff(user):
		return ""
	vet = vet_of(user)
	if not vet:
		return DENY_ALL
	return (
		f"`tab{doctype}`.`consult` in "
		f"(select `name` from `tabTeleconsultation` where `vet` = {frappe.db.escape(vet)})"
	)


def _clinical_has_permission(doc, user):
	user = user or frappe.session.user
	if is_staff(user):
		return True
	vet = vet_of(user)
	return bool(vet and doc.consult) and frappe.db.get_value("Teleconsultation", doc.consult, "vet") == vet


def consult_note_query(user=None):
	return _clinical_query("Consult Note", user)


def consult_note_has_permission(doc, ptype=None, user=None, debug=False):
	return _clinical_has_permission(doc, user)


def vet_prescription_query(user=None):
	return _clinical_query("Vet Prescription", user)


def vet_prescription_has_permission(doc, ptype=None, user=None, debug=False):
	return _clinical_has_permission(doc, user)


def referral_query(user=None):
	return _clinical_query("Referral", user)


def referral_has_permission(doc, ptype=None, user=None, debug=False):
	return _clinical_has_permission(doc, user)


# ---------- Consultation Message (owner and vet of the consult) ----------
def consultation_message_query(user=None):
	user = user or frappe.session.user
	if is_staff(user):
		return ""
	conditions = []
	owner, vet = owner_of(user), vet_of(user)
	if owner:
		conditions.append(f"`pet_owner` = {frappe.db.escape(owner)}")
	if vet:
		conditions.append(f"`vet` = {frappe.db.escape(vet)}")
	if not conditions:
		return DENY_ALL
	return (
		"`tabConsultation Message`.`consult` in "
		f"(select `name` from `tabTeleconsultation` where {' or '.join(conditions)})"
	)


def consultation_message_has_permission(doc, ptype=None, user=None, debug=False):
	user = user or frappe.session.user
	if is_staff(user):
		return True
	pet_owner, vet = frappe.db.get_value("Teleconsultation", doc.consult, ["pet_owner", "vet"]) or (
		None,
		None,
	)
	owner, own_vet = owner_of(user), vet_of(user)
	return (bool(owner) and pet_owner == owner) or (bool(own_vet) and vet == own_vet)


# ---------- Vet Review (the owner who wrote it, the vet it is about) ----------
def vet_review_query(user=None):
	user = user or frappe.session.user
	if is_staff(user):
		return ""
	conditions = []
	owner, vet = owner_of(user), vet_of(user)
	if owner:
		conditions.append(f"`tabVet Review`.`pet_owner` = {frappe.db.escape(owner)}")
	if vet:
		conditions.append(f"`tabVet Review`.`vet` = {frappe.db.escape(vet)}")
	return "(" + " or ".join(conditions) + ")" if conditions else DENY_ALL


def vet_review_has_permission(doc, ptype=None, user=None, debug=False):
	user = user or frappe.session.user
	if is_staff(user):
		return True
	owner, vet = owner_of(user), vet_of(user)
	return (bool(owner) and doc.pet_owner == owner) or (bool(vet) and doc.vet == vet)


# ---------- Vet Strike and Vet Payout (staff, and the vet they are about) ----------
def vet_strike_query(user=None):
	return _own_vet_query("Vet Strike", user)


def vet_strike_has_permission(doc, ptype=None, user=None, debug=False):
	return _own_vet_has_permission(doc, user)


def vet_payout_query(user=None):
	return _own_vet_query("Vet Payout", user)


def vet_payout_has_permission(doc, ptype=None, user=None, debug=False):
	return _own_vet_has_permission(doc, user)
