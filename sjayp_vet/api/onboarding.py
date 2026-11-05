import frappe
from frappe import _

from sjayp_vet.integrations import paystack

APPLICATION_FIELDS = (
	"full_name",
	"phone",
	"photo",
	"bio",
	"years_of_experience",
	"vcn_registration_no",
	"licence_expiry",
	"licence_file",
	"bank_code",
	"account_number",
)
CHILD_TABLES = {
	"specialties": ("specialty",),
	"species_treated": ("species",),
	"fees": ("consultation_type", "fee"),
	"availability": ("weekday", "start_time", "end_time"),
}
EDITABLE_STATUSES = {"Draft", "Rejected"}
BANKS_CACHE_KEY = "sjayp_vet:paystack_banks"


def _own_application():
	name = frappe.db.get_value("Veterinarian", {"user": frappe.session.user}, "name")
	if not name:
		frappe.throw(_("No vet application found for this account."), frappe.PermissionError)
	return frappe.get_doc("Veterinarian", name)


def _validate_private_file(file_url):
	if not file_url:
		return
	owner = frappe.db.get_value("File", {"file_url": file_url, "is_private": 1}, "owner")
	if owner != frappe.session.user:
		frappe.throw(_("Upload your licence as a private file from this account."))


@frappe.whitelist()
def get_application():
	vet = _own_application()
	data = {
		k: vet.get(k)
		for k in ("name", "verification_status", "account_name", "review_notes", *APPLICATION_FIELDS)
	}
	for table, fields in CHILD_TABLES.items():
		data[table] = [{f: row.get(f) for f in fields} for row in vet.get(table)]
	return data


@frappe.whitelist(methods=["POST"])
def save_application(data: dict | str):
	data = frappe.parse_json(data)
	vet = _own_application()
	if vet.verification_status not in EDITABLE_STATUSES:
		frappe.throw(_("Your application is {0} and can't be edited here.").format(vet.verification_status))

	vet.update({k: data[k] for k in APPLICATION_FIELDS if k in data})
	for table, fields in CHILD_TABLES.items():
		if table in data:
			vet.set(table, [{f: row.get(f) for f in fields} for row in (data[table] or [])])
	_validate_private_file(vet.licence_file)
	vet.save(ignore_permissions=True)
	return get_application()


@frappe.whitelist(methods=["POST"])
def submit_application():
	vet = _own_application()
	vet.submit_application()
	vet.save(ignore_permissions=True)
	return {"verification_status": vet.verification_status}


@frappe.whitelist()
def list_banks():
	banks = frappe.cache.get_value(BANKS_CACHE_KEY)
	if not banks:
		banks = paystack.list_banks()
		frappe.cache.set_value(BANKS_CACHE_KEY, banks, expires_in_sec=24 * 60 * 60)
	return banks
