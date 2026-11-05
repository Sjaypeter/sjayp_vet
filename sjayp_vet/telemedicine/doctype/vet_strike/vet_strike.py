# Copyright (c) 2026, Saint-John Peter and contributors
# For license information, please see license.txt

# import frappe
from frappe.model.document import Document


class VetStrike(Document):
	# begin: auto-generated types
	# This code is auto-generated. Do not modify anything in this block.

	from typing import TYPE_CHECKING

	if TYPE_CHECKING:
		from frappe.types import DF

		consult: DF.Link | None
		reason: DF.SmallText
		struck_on: DF.Datetime
		vet: DF.Link
	# end: auto-generated types

	pass
