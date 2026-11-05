import frappe
from frappe import _

from sjayp_vet import consultations
from sjayp_vet.permissions import vet_of


def _own_consult(consult):
	doc = frappe.get_doc("Teleconsultation", consult, for_update=True)
	if not vet_of() or doc.vet != vet_of():
		frappe.throw(_("Not permitted."), frappe.PermissionError)
	return doc


@frappe.whitelist(methods=["POST"])
def start_consult(consult: str):
	return consultations.start(_own_consult(consult))


@frappe.whitelist(methods=["POST"])
def end_consult(consult: str):
	return consultations.end(_own_consult(consult))


@frappe.whitelist(methods=["POST"])
def complete_consult(consult: str):
	return consultations.complete(_own_consult(consult))


@frappe.whitelist(methods=["POST"])
def open_note(consult: str):
	doc = _own_consult(consult)
	consultations.require_editable(doc)
	return consultations.open_note(doc)
