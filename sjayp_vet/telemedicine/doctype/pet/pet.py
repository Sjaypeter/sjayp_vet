# Copyright (c) 2026, Saint-John Peter and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import flt, getdate, today


class Pet(Document):
	def validate(self):
		if self.breed and frappe.db.get_value("Breed", self.breed, "species") != self.species:
			frappe.throw(_("{0} is not a {1} breed.").format(self.breed, self.species))
		if flt(self.weight_kg) < 0:
			frappe.throw(_("Weight cannot be negative."))
		if self.date_of_birth and getdate(self.date_of_birth) > getdate(today()):
			frappe.throw(_("Date of birth cannot be in the future."))
