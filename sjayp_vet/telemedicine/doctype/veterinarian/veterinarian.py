# Copyright (c) 2026, Saint-John Peter and contributors
# For license information, please see license.txt

from itertools import pairwise

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import flt, get_time


class Veterinarian(Document):
	def validate(self):
		self.validate_availability()
		self.validate_fees()

	def validate_availability(self):
		by_day = {}
		for row in self.availability:
			start, end = get_time(row.start_time), get_time(row.end_time)
			if end <= start:
				frappe.throw(_("Availability row {0}: end time must be after start time.").format(row.idx))
			by_day.setdefault(row.weekday, []).append((start, end, row.idx))

		for weekday, slots in by_day.items():
			slots.sort()
			for (_start1, end1, idx1), (start2, _end2, idx2) in pairwise(slots):
				if start2 < end1:
					frappe.throw(
						_("Availability rows {0} and {1} overlap on {2}.").format(idx1, idx2, weekday)
					)

	def validate_fees(self):
		seen = set()
		for row in self.fees:
			if row.consultation_type in seen:
				frappe.throw(_("Only one fee per consultation type ({0}).").format(row.consultation_type))
			seen.add(row.consultation_type)

			min_fee, max_fee = frappe.db.get_value(
				"Consultation Type", row.consultation_type, ["min_fee", "max_fee"]
			)
			if not flt(min_fee) <= flt(row.fee) <= flt(max_fee):
				frappe.throw(
					_("{0} fee must be between ₦{1:,.0f} and ₦{2:,.0f}.").format(
						row.consultation_type, flt(min_fee), flt(max_fee)
					)
				)
