from collections import defaultdict

import frappe
from frappe import _
from frappe.utils import flt

from sjayp_vet.billing.report.vet_earnings.vet_earnings import date_range

TC = "Teleconsultation"
FIELDS = ("consults", "collected", "refunded", "commission", "paystack_fees", "paid_out")


def columns():
	return [
		{"fieldname": "month", "label": _("Month"), "fieldtype": "Data", "width": 100},
		{"fieldname": "consults", "label": _("Paid consults"), "fieldtype": "Int", "width": 110},
		{"fieldname": "collected", "label": _("Collected"), "fieldtype": "Currency", "width": 130},
		{"fieldname": "refunded", "label": _("Refunded"), "fieldtype": "Currency", "width": 120},
		{"fieldname": "commission", "label": _("Commission"), "fieldtype": "Currency", "width": 130},
		{"fieldname": "paystack_fees", "label": _("Paystack fees"), "fieldtype": "Currency", "width": 130},
		{"fieldname": "net", "label": _("Net to platform"), "fieldtype": "Currency", "width": 140},
		{"fieldname": "paid_out", "label": _("Paid to vets"), "fieldtype": "Currency", "width": 130},
	]


def _rows(doctype, date_field, value_field, extra_filters):
	return frappe.get_all(
		doctype,
		filters=[*extra_filters, [date_field, "is", "set"]],
		fields=[f"{date_field} as on", f"{value_field} as value"] if value_field else [f"{date_field} as on"],
	)


def execute(filters=None):
	filters = frappe._dict(filters or {})
	start, end = date_range(filters)
	window = lambda field: [[field, ">=", start], [field, "<", end]]  # noqa: E731
	months = defaultdict(lambda: frappe._dict(dict.fromkeys(FIELDS, 0)))

	payments = frappe.get_all(
		"Consultation Payment",
		filters=[["status", "in", ["Success", "Refunded", "Orphaned"]], *window("paid_at")],
		fields=["paid_at", "amount", "paystack_fee"],
	)
	for p in payments:
		m = months[p.paid_at.strftime("%Y-%m")]
		m.collected += flt(p.amount)
		m.paystack_fees += flt(p.paystack_fee)

	for r in frappe.get_all(
		"Consultation Refund",
		filters=[["status", "=", "Processed"], *window("processed_on")],
		fields=["processed_on", "amount"],
	):
		months[r.processed_on.strftime("%Y-%m")].refunded += flt(r.amount)

	for c in frappe.get_all(
		TC, filters=[["payment_status", "=", "Paid"], *window("paid_on")], fields=["paid_on", "platform_fee"]
	):
		m = months[c.paid_on.strftime("%Y-%m")]
		m.commission += flt(c.platform_fee)
		m.consults += 1

	for v in frappe.get_all(
		"Vet Payout", filters=[["status", "=", "Paid"], *window("paid_on")], fields=["paid_on", "total"]
	):
		months[v.paid_on.strftime("%Y-%m")].paid_out += flt(v.total)

	rows = [
		{"month": key, **months[key], "net": months[key].commission - months[key].paystack_fees}
		for key in sorted(months)
	]
	chart = {
		"data": {
			"labels": [r["month"] for r in rows],
			"datasets": [
				{"name": _("Commission"), "values": [r["commission"] for r in rows]},
				{"name": _("Net to platform"), "values": [r["net"] for r in rows]},
			],
		},
		"type": "bar",
	}
	return columns(), rows, None, chart
