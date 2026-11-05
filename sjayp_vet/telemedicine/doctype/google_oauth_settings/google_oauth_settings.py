# Copyright (c) 2026, Saint-John Peter and contributors
# For license information, please see license.txt

from frappe.model.document import Document

from sjayp_vet.integrations import google


class GoogleOAuthSettings(Document):
	def validate(self):
		self.redirect_uri = google.redirect_uri()
		self.scope = google.SCOPES
