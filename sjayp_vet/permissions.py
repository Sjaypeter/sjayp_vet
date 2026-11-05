"""Row-level access.

Query conditions filter list views and get_list. has_permission hooks can only
deny access, so they return an explicit False whenever the record isn't the user's.
"""

import frappe

STAFF_ROLES = {"System Manager", "Platform Admin", "Vet Verifier"}
DENY_ALL = "1=0"


def is_staff(user=None):
	user = user or frappe.session.user
	return user == "Administrator" or bool(STAFF_ROLES & set(frappe.get_roles(user)))


def owner_of(user=None):
	return frappe.db.get_value("Pet Owner", {"user": user or frappe.session.user}, "name")


def vet_of(user=None):
	return frappe.db.get_value("Veterinarian", {"user": user or frappe.session.user}, "name")


# ---------- Pet Owner ----------
def pet_owner_query(user=None):
	user = user or frappe.session.user
	if is_staff(user):
		return ""
	return f"`tabPet Owner`.`user` = {frappe.db.escape(user)}"


def pet_owner_has_permission(doc, ptype=None, user=None, debug=False):
	user = user or frappe.session.user
	return is_staff(user) or doc.user == user


# ---------- Pet ----------
def pet_query(user=None):
	user = user or frappe.session.user
	if is_staff(user):
		return ""
	owner = owner_of(user)
	# Phase 4 adds: vets also see pets they have a consult with.
	return f"`tabPet`.`pet_owner` = {frappe.db.escape(owner)}" if owner else DENY_ALL


def pet_has_permission(doc, ptype=None, user=None, debug=False):
	user = user or frappe.session.user
	if is_staff(user):
		return True
	owner = owner_of(user)
	return bool(owner) and doc.pet_owner == owner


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
	user = user or frappe.session.user
	if is_staff(user):
		return ""
	vet = vet_of(user)
	return f"`tabVet Time Off`.`vet` = {frappe.db.escape(vet)}" if vet else DENY_ALL


def vet_time_off_has_permission(doc, ptype=None, user=None, debug=False):
	user = user or frappe.session.user
	if is_staff(user):
		return True
	vet = vet_of(user)
	return bool(vet) and doc.vet == vet
