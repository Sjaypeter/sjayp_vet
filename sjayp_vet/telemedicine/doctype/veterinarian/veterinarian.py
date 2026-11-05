import re
from itertools import pairwise

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import cint, flt, get_time, getdate, now_datetime, today

from sjayp_vet.integrations import paystack
from sjayp_vet.utils import normalize_ng_phone

# action: (allowed current statuses, new status)
TRANSITIONS = {
	"submit": ({"Draft", "Rejected"}, "Submitted"),
	"start_review": ({"Submitted"}, "Under Review"),
	"approve": ({"Under Review"}, "Approved"),
	"reject": ({"Submitted", "Under Review"}, "Rejected"),
	"suspend": ({"Approved"}, "Suspended"),
	"reinstate": ({"Suspended"}, "Approved"),
}


class Veterinarian(Document):
	# ---------- validation ----------
	def validate(self):
		if self.phone:
			self.phone = normalize_ng_phone(self.phone)
		self.validate_numbers()
		self.validate_availability()
		self.validate_fees()
		self.track_bank_changes()
		self.guard_accepting_bookings()

	def validate_numbers(self):
		if self.account_number and not re.fullmatch(r"\d{10}", self.account_number):
			frappe.throw(_("Account number must be exactly 10 digits (NUBAN)."))
		if not 0 <= cint(self.years_of_experience) <= 60:
			frappe.throw(_("Years of experience must be between 0 and 60."))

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

	def track_bank_changes(self):
		if self.is_new():
			return
		before = self.get_doc_before_save()
		if before and (before.bank_code, before.account_number) != (self.bank_code, self.account_number):
			self.account_name = None
			if self.paystack_recipient_code:
				self.bank_details_changed = 1
				self.is_accepting_bookings = 0

	def guard_accepting_bookings(self):
		turning_on = self.is_accepting_bookings and self.has_value_changed("is_accepting_bookings")
		if turning_on and not self.can_accept_bookings():
			frappe.throw(
				_(
					"You can accept bookings once you are approved, your licence is current, "
					"your bank account is verified and your Google Calendar is connected."
				)
			)
		if self.verification_status != "Approved":
			self.is_accepting_bookings = 0

	def can_accept_bookings(self):
		return (
			self.google_status == "Connected"
			and self.verification_status == "Approved"
			and bool(self.paystack_recipient_code)
			and not self.bank_details_changed
			and bool(self.licence_expiry)
			and getdate(self.licence_expiry) > getdate(today())
		)

	# ---------- review checks ----------
	def check_ready_for_review(self):
		required = {
			"phone": _("Phone"),
			"vcn_registration_no": _("VCN registration number"),
			"licence_expiry": _("Licence expiry date"),
			"licence_file": _("Licence document"),
			"bank_code": _("Bank"),
			"account_number": _("Account number"),
		}
		missing = [label for fieldname, label in required.items() if not self.get(fieldname)]
		if not self.species_treated:
			missing.append(_("Species you treat"))
		if not self.fees:
			missing.append(_("At least one consultation fee"))
		if not self.availability:
			missing.append(_("Weekly availability"))
		if missing:
			frappe.throw(
				_("Please complete: {0}").format(", ".join(missing)), title=_("Application incomplete")
			)
		if getdate(self.licence_expiry) <= getdate(today()):
			frappe.throw(_("The licence has expired. Upload a current licence."))

	def check_payout_ready(self):
		if not self.paystack_recipient_code or self.bank_details_changed:
			frappe.throw(_("Verify the bank account before approving."))

	# ---------- status changes ----------
	def transition(self, action):
		allowed_from, new_status = TRANSITIONS[action]
		if self.verification_status not in allowed_from:
			frappe.throw(
				_("Cannot {0} a vet whose status is {1}.").format(
					action.replace("_", " "), self.verification_status
				)
			)
		self.verification_status = new_status

	def submit_application(self):
		self.check_ready_for_review()
		self.transition("submit")
		self.submitted_on = now_datetime()

	def approve(self):
		self.check_ready_for_review()
		self.check_payout_ready()
		self.transition("approve")
		self.approved_on = now_datetime()
		self.approved_by = frappe.session.user
		self.review_notes = None
		grant_veterinarian_role(self.user)

	def reject(self, reason):
		self.transition("reject")
		self.review_notes = require_reason(reason)

	def suspend(self, reason):
		self.transition("suspend")
		self.review_notes = require_reason(reason)
		self.is_accepting_bookings = 0

	def reinstate(self):
		self.check_ready_for_review()
		self.check_payout_ready()
		self.transition("reinstate")
		self.review_notes = None

	def ensure_paystack_recipient(self):
		"""Resolve the account and create a transfer recipient. Idempotent."""
		if self.paystack_recipient_code and not self.bank_details_changed:
			return self.paystack_recipient_code
		if not (self.bank_code and self.account_number):
			frappe.throw(_("Bank details are missing."))
		self.account_name = paystack.resolve_account(self.account_number, self.bank_code)
		self.paystack_recipient_code = paystack.create_recipient(
			self.account_name, self.account_number, self.bank_code
		)
		self.bank_details_changed = 0
		return self.paystack_recipient_code


def require_reason(reason):
	reason = (reason or "").strip()
	if not reason:
		frappe.throw(_("A reason is required."))
	return reason


def grant_veterinarian_role(user):
	doc = frappe.get_doc("User", user)
	doc.set("roles", [row for row in doc.roles if row.role != "Vet Applicant"])
	if not any(row.role == "Veterinarian" for row in doc.roles):
		doc.append("roles", {"role": "Veterinarian"})
	doc.save(ignore_permissions=True)
