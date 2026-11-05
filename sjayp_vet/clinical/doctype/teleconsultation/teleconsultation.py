# Copyright (c) 2026, Saint-John Peter and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import get_datetime, now_datetime, time_diff_in_hours


class Teleconsultation(Document):
	# begin: auto-generated types
	# This code is auto-generated. Do not modify anything in this block.

	from typing import TYPE_CHECKING

	if TYPE_CHECKING:
		from frappe.types import DF

		calendar_event_id: DF.Data | None
		cancel_reason: DF.SmallText | None
		cancelled_by: DF.Link | None
		cancelled_by_role: DF.Literal["", "Owner", "Vet", "Support", "System"]
		cancelled_on: DF.Datetime | None
		chief_complaint: DF.SmallText | None
		completed_on: DF.Datetime | None
		confirmation_sent: DF.Check
		consultation_type: DF.Link
		ended_on: DF.Datetime | None
		fee: DF.Currency
		follow_up_until: DF.Datetime | None
		hold_expires_at: DF.Datetime | None
		meet_alerted: DF.Check
		meet_error: DF.SmallText | None
		meet_status: DF.Literal["Not Created", "Pending", "Created", "Failed"]
		meet_url: DF.Data | None
		no_show_decided_by: DF.Link | None
		no_show_decision: DF.Literal["", "Owner No-Show", "Vet No-Show", "Consult Happened"]
		no_show_flagged_on: DF.Datetime | None
		no_show_note: DF.SmallText | None
		outcome: DF.Literal["", "Resolved", "Prescription issued", "Referred", "Needs physical exam"]
		owner_joined_at: DF.Datetime | None
		paid_on: DF.Datetime | None
		parent_consult: DF.Link | None
		payment_status: DF.Literal["Unpaid", "Paid", "Refunded"]
		payout_status: DF.Literal["Not Due", "Due", "Processing", "Paid", "Withheld"]
		pet: DF.Link | None
		pet_owner: DF.Link
		platform_fee: DF.Currency
		refund_status: DF.Literal["Not Applicable", "Due", "Processing", "Refunded", "Failed"]
		reminder_24h_sent: DF.Check
		reminder_30m_sent: DF.Check
		reschedule_count: DF.Int
		scheduled_end: DF.Datetime
		scheduled_start: DF.Datetime
		started_on: DF.Datetime | None
		status: DF.Literal[
			"Pending Payment",
			"Expired",
			"Confirmed",
			"In Progress",
			"Awaiting Notes",
			"Completed",
			"Closed",
			"Cancelled",
			"No-Show Review",
			"Owner No-Show",
			"Vet No-Show",
		]
		symptom_duration: DF.Data | None
		vet: DF.Link
		vet_joined_at: DF.Datetime | None
		vet_share: DF.Currency
	# end: auto-generated types

	def validate(self):
		if get_datetime(self.scheduled_end) <= get_datetime(self.scheduled_start):
			frappe.throw(_("A consultation must end after it starts."))

	def hours_until_start(self):
		return time_diff_in_hours(self.scheduled_start, now_datetime())


def on_doctype_update():
	frappe.db.add_index("Teleconsultation", ["vet", "scheduled_start"])
	frappe.db.add_index("Teleconsultation", ["pet_owner", "scheduled_start"])
