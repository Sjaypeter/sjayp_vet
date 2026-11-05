from collections import Counter, defaultdict

import frappe
from frappe import _
from frappe.utils import add_days, now_datetime

from sjayp_vet import strikes
from sjayp_vet.billing.report.vet_earnings.vet_earnings import date_range

TC = "Teleconsultation"
COUNTERS = ("booked", "completed", "owner_no_show", "vet_no_show", "vet_cancelled", "refunded")


def columns():
	return [
		{"fieldname": "vet", "label": _("Vet"), "fieldtype": "Link", "options": "Veterinarian", "width": 130},
		{"fieldname": "vet_name", "label": _("Name"), "fieldtype": "Data", "width": 180},
		{"fieldname": "booked", "label": _("Booked"), "fieldtype": "Int", "width": 90},
		{"fieldname": "completed", "label": _("Completed"), "fieldtype": "Int", "width": 100},
		{"fieldname": "owner_no_show", "label": _("Owner no-shows"), "fieldtype": "Int", "width": 120},
		{"fieldname": "vet_no_show", "label": _("Vet no-shows"), "fieldtype": "Int", "width": 110},
		{"fieldname": "vet_cancelled", "label": _("Vet cancellations"), "fieldtype": "Int", "width": 130},
		{"fieldname": "refunded", "label": _("Refunded"), "fieldtype": "Int", "width": 100},
		{"fieldname": "refund_rate", "label": _("Refund rate %"), "fieldtype": "Percent", "width": 110},
		{"fieldname": "active_strikes", "label": _("Active strikes"), "fieldtype": "Int", "width": 110},
	]


def execute(filters=None):
	filters = frappe._dict(filters or {})
	start, end = date_range(filters)
	consults = frappe.get_all(
		TC,
		filters=[
			["status", "not in", ["Pending Payment", "Expired"]],
			["scheduled_start", ">=", start],
			["scheduled_start", "<", end],
		],
		fields=["vet", "status", "cancelled_by_role", "refund_status"],
	)
	stats = defaultdict(lambda: frappe._dict(dict.fromkeys(COUNTERS, 0)))
	for c in consults:
		s = stats[c.vet]
		s.booked += 1
		s.completed += c.status in ("Completed", "Closed")
		s.owner_no_show += c.status == "Owner No-Show"
		s.vet_no_show += c.status == "Vet No-Show"
		s.vet_cancelled += c.status == "Cancelled" and c.cancelled_by_role == "Vet"
		s.refunded += c.refund_status in ("Processing", "Refunded")

	_limit, window = strikes.limits()
	active = Counter(
		frappe.get_all(
			"Vet Strike", filters=[["struck_on", ">=", add_days(now_datetime(), -window)]], pluck="vet"
		)
	)
	vets = set(stats) | set(active)
	names = (
		dict(
			frappe.get_all(
				"Veterinarian",
				filters={"name": ["in", list(vets)]},
				fields=["name", "full_name"],
				as_list=True,
			)
		)
		if vets
		else {}
	)
	rows = []
	for vet in vets:
		s = stats[vet]
		rows.append(
			{
				"vet": vet,
				"vet_name": names.get(vet),
				**s,
				"refund_rate": round(100 * s.refunded / s.booked, 1) if s.booked else 0,
				"active_strikes": active.get(vet, 0),
			}
		)
	rows.sort(key=lambda r: (-(r["vet_no_show"] + r["vet_cancelled"]), -r["active_strikes"], -r["booked"]))
	return columns(), rows
