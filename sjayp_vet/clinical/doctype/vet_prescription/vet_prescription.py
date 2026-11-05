import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import now_datetime

from sjayp_vet.consultations import apply_consult_details


class VetPrescription(Document):
	def validate(self):
		consult = apply_consult_details(self)
		if not frappe.get_cached_value("Consultation Type", consult.consultation_type, "allows_prescription"):
			frappe.throw(
				_("{0} consultations can't include prescriptions.").format(consult.consultation_type)
			)
		if not consult.pet:
			frappe.throw(_("A prescription needs a patient."))
		if not self.items:
			frappe.throw(_("Add at least one medicine."))

		livestock = frappe.get_cached_value("Species", self.species, "is_livestock")
		for row in self.items:
			drug = frappe.db.get_value("Vet Drug", row.drug, ["controlled", "is_active"], as_dict=True)
			if drug.controlled:
				frappe.throw(
					_("Row {0}: {1} is a controlled drug and can't be prescribed remotely.").format(
						row.idx, row.drug
					)
				)
			if not drug.is_active:
				frappe.throw(_("Row {0}: {1} is no longer available.").format(row.idx, row.drug))
			if livestock and not (row.withdrawal_period or "").strip():
				frappe.throw(_("Row {0}: enter the withdrawal period for this food animal.").format(row.idx))

	def before_submit(self):
		self.issued_on = now_datetime()
