# Copyright (c) 2026, Saint-John Peter and contributors
# For license information, please see license.txt

# import frappe
from frappe.model.document import Document

from sjayp_vet.utils import normalize_ng_phone


class PetOwner(Document):
	def validate(self):
		self.phone = normalize_ng_phone(self.phone)
