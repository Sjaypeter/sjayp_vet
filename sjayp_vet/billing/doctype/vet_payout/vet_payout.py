# Copyright (c) 2026, Saint-John Peter and contributors
# For license information, please see license.txt

from frappe.model.document import Document


class VetPayout(Document):
	# begin: auto-generated types
	# This code is auto-generated. Do not modify anything in this block.

	from typing import TYPE_CHECKING

	if TYPE_CHECKING:
		from frappe.types import DF

		from sjayp_vet.billing.doctype.vet_payout_item.vet_payout_item import VetPayoutItem

		approved_by: DF.Link | None
		approved_on: DF.Datetime | None
		consult_count: DF.Int
		failure_reason: DF.SmallText | None
		items: DF.Table[VetPayoutItem]
		paid_on: DF.Datetime | None
		period_end: DF.Date | None
		period_start: DF.Date | None
		recipient_code: DF.Data | None
		status: DF.Literal["Draft", "Approved", "Queued", "Paid", "Failed", "Cancelled"]
		total: DF.Currency
		transfer_code: DF.Data | None
		transfer_reference: DF.Data | None
		transfer_status: DF.Data | None
		vet: DF.Link
		vet_name: DF.Data | None
	# end: auto-generated types

	pass
