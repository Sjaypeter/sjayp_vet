# Copyright (c) 2026, Saint-John Peter and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import get_datetime, now_datetime, time_diff_in_hours


class Teleconsultation(Document):
	def validate(self):
		if get_datetime(self.scheduled_end) <= get_datetime(self.scheduled_start):
			frappe.throw(_("A consultation must end after it starts."))

	def hours_until_start(self):
		return time_diff_in_hours(self.scheduled_start, now_datetime())


def on_doctype_update():
	frappe.db.add_index("Teleconsultation", ["vet", "scheduled_start"])
	frappe.db.add_index("Teleconsultation", ["pet_owner", "scheduled_start"])
