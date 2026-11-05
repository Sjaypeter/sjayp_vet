# Copyright (c) 2026, Saint-John Peter and contributors
# For license information, please see license.txt

# import frappe
from frappe.model.document import Document


class VetReview(Document):
	# begin: auto-generated types
	# This code is auto-generated. Do not modify anything in this block.

	from typing import TYPE_CHECKING

	if TYPE_CHECKING:
		from frappe.types import DF

		comment: DF.SmallText | None
		consult: DF.Link
		is_published: DF.Check
		moderation_note: DF.SmallText | None
		pet_owner: DF.Link
		rating: DF.Int
		vet: DF.Link
	# end: auto-generated types

	pass
