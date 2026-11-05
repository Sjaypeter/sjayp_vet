# Copyright (c) 2026, Saint-John Peter and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import get_datetime


class VetTimeOff(Document):
	def validate(self):
		if get_datetime(self.to_datetime) <= get_datetime(self.from_datetime):
			frappe.throw(_("Time off must end after it starts."))
