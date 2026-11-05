import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import cint, flt, getdate, today


class Pet(Document):
	def validate(self):
		if self.breed and frappe.db.get_value("Breed", self.breed, "species") != self.species:
			frappe.throw(_("{0} is not a {1} breed.").format(self.breed, self.species))
		weight = flt(self.weight_kg)
		if weight < 0:
			frappe.throw(_("Weight cannot be negative."))
		if weight > 2000:
			frappe.throw(_("Weight looks too high. Enter it in kilograms."))
		if not 0 <= cint(self.approx_age_months) <= 600:
			frappe.throw(_("Approximate age must be between 0 and 600 months."))
		if self.date_of_birth and getdate(self.date_of_birth) > getdate(today()):
			frappe.throw(_("Date of birth cannot be in the future."))
