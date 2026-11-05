import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import now_datetime

from sjayp_vet.consultations import apply_consult_details


class Referral(Document):
	def validate(self):
		apply_consult_details(self)
		if not (self.facility or (self.other_facility or "").strip()):
			frappe.throw(_("Choose a partner facility or name another facility."))

	def before_submit(self):
		self.issued_on = now_datetime()
