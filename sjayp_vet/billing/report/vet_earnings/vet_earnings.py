import frappe
from frappe import _
from frappe.query_builder import Case
from frappe.query_builder.functions import Count, Sum
from frappe.utils import add_days, add_months, getdate, today

from sjayp_vet.permissions import is_staff, vet_of


def date_range(filters):
	start = getdate(filters.get("from_date") or add_months(today(), -1))
	end = getdate(filters.get("to_date") or today())
	return start, add_days(end, 1)


def columns():
	return [
		{"fieldname": "vet", "label": _("Vet"), "fieldtype": "Link", "options": "Veterinarian", "width": 130},
		{"fieldname": "vet_name", "label": _("Name"), "fieldtype": "Data", "width": 180},
		{"fieldname": "consults", "label": _("Paid consults"), "fieldtype": "Int", "width": 110},
		{"fieldname": "gross", "label": _("Fees"), "fieldtype": "Currency", "width": 120},
		{"fieldname": "commission", "label": _("Commission"), "fieldtype": "Currency", "width": 120},
		{"fieldname": "pending", "label": _("Not yet due"), "fieldtype": "Currency", "width": 120},
		{"fieldname": "due", "label": _("Due"), "fieldtype": "Currency", "width": 120},
		{"fieldname": "processing", "label": _("In payout"), "fieldtype": "Currency", "width": 120},
		{"fieldname": "paid", "label": _("Paid out"), "fieldtype": "Currency", "width": 120},
		{"fieldname": "withheld", "label": _("Withheld"), "fieldtype": "Currency", "width": 120},
	]


def execute(filters=None):
	filters = frappe._dict(filters or {})
	vet = filters.get("vet")
	if not is_staff():
		vet = vet_of()
		if not vet:
			return columns(), []
	start, end = date_range(filters)
	tc = frappe.qb.DocType("Teleconsultation")

	def share(*statuses):
		return Sum(Case().when(tc.payout_status.isin(list(statuses)), tc.vet_share).else_(0))

	query = (
		frappe.qb.from_(tc)
		.select(
			tc.vet,
			Count(tc.name).as_("consults"),
			Sum(tc.fee).as_("gross"),
			Sum(tc.platform_fee).as_("commission"),
			Sum(
				Case()
				.when(tc.payout_status.isnull() | tc.payout_status.isin(["", "Not Due"]), tc.vet_share)
				.else_(0)
			).as_("pending"),
			share("Due").as_("due"),
			share("Processing").as_("processing"),
			share("Paid").as_("paid"),
			share("Withheld").as_("withheld"),
		)
		.where(tc.payment_status == "Paid")
		.where(tc.scheduled_start >= start)
		.where(tc.scheduled_start < end)
		.groupby(tc.vet)
	)
	if vet:
		query = query.where(tc.vet == vet)
	rows = query.run(as_dict=True)

	names = (
		dict(
			frappe.get_all(
				"Veterinarian",
				filters={"name": ["in", [r.vet for r in rows]]},
				fields=["name", "full_name"],
				as_list=True,
			)
		)
		if rows
		else {}
	)
	for row in rows:
		row.vet_name = names.get(row.vet)
	return columns(), sorted(rows, key=lambda r: -(r.gross or 0))
