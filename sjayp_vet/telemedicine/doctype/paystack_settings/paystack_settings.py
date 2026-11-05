# Copyright (c) 2026, Saint-John Peter and contributors
# For license information, please see license.txt

from frappe.model.document import Document
from frappe.utils import get_url

WEBHOOK_PATH = "/api/method/sjayp_vet.api.webhooks.paystack"


class PaystackSettings(Document):
	def validate(self):
		self.webhook_url = get_url(WEBHOOK_PATH)
