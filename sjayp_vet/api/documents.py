import frappe
from frappe import _
from frappe.utils.pdf import get_pdf

from sjayp_vet.api.pets import _current_owner as current_owner
from sjayp_vet.permissions import is_staff, vet_of

TEMPLATES = {
	"Vet Prescription": "sjayp_vet/templates/print/prescription.html",
	"Referral": "sjayp_vet/templates/print/referral.html",
}


def render(doc):
	if doc.doctype == "Referral" and doc.facility:
		doc.facility_name_display = frappe.db.get_value("Partner Facility", doc.facility, "facility_name")
	# Security review: the template path comes only from the TEMPLATES constant (keys are checked
	# by callers); no user input reaches render_template.
	return frappe.render_template(TEMPLATES[doc.doctype], {"doc": doc})  # nosemgrep


def _can_view(consult):
	if is_staff():
		return True
	pet_owner, vet = frappe.db.get_value("Teleconsultation", consult, ["pet_owner", "vet"])
	return frappe.db.get_value("Pet Owner", pet_owner, "user") == frappe.session.user or vet == vet_of()


@frappe.whitelist()
def consult_documents(consult: str):
	"""What the owner sees after a consultation."""
	if frappe.db.get_value("Teleconsultation", consult, "pet_owner") != current_owner():
		frappe.throw(_("Not permitted."), frappe.PermissionError)
	status = frappe.db.get_value("Teleconsultation", consult, "status")
	note = (
		frappe.db.get_value("Consult Note", consult, ["outcome", "owner_summary"], as_dict=True)
		if status in ("Completed", "Closed")
		else None
	)
	documents = {
		doctype: frappe.get_all(
			doctype,
			filters={"consult": consult, "docstatus": 1},
			fields=["name", "issued_on"],
			order_by="issued_on",
		)
		for doctype in TEMPLATES
	}
	return {
		"status": status,
		"outcome": note.outcome if note else None,
		"summary": note.owner_summary if note else None,
		"prescriptions": documents["Vet Prescription"],
		"referrals": documents["Referral"],
	}


@frappe.whitelist()
def download(doctype: str, name: str):
	if doctype not in TEMPLATES:
		frappe.throw(_("Not permitted."), frappe.PermissionError)
	doc = frappe.get_doc(doctype, name)
	if doc.docstatus != 1 or not _can_view(doc.consult):
		frappe.throw(_("Not permitted."), frappe.PermissionError)
	frappe.local.response.filename = f"{name}.pdf"
	frappe.local.response.filecontent = get_pdf(render(doc))
	frappe.local.response.type = "pdf"
