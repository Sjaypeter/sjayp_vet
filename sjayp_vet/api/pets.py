import frappe
from frappe import _

PET_FIELDS = (
	"pet_name",
	"species",
	"breed",
	"sex",
	"neutered",
	"date_of_birth",
	"approx_age_months",
	"weight_kg",
	"microchip_no",
	"photo",
)
HISTORY_FIELDS = ("entry_type", "detail", "date", "notes")


def _current_owner():
	owner = frappe.db.get_value("Pet Owner", {"user": frappe.session.user}, "name")
	if not owner:
		frappe.throw(_("Only pet owners can do this."), frappe.PermissionError)
	return owner


def _get_own_pet(name):
	pet = frappe.get_doc("Pet", name)
	if pet.pet_owner != _current_owner():
		frappe.throw(_("Not permitted."), frappe.PermissionError)
	return pet


@frappe.whitelist()
def list_pets():
	return frappe.get_all(
		"Pet",
		filters={"pet_owner": _current_owner(), "is_active": 1},
		fields=["name", *PET_FIELDS],
		order_by="pet_name asc",
	)


@frappe.whitelist()
def get_pet(name: str):
	pet = _get_own_pet(name)
	data = {k: pet.get(k) for k in ("name", *PET_FIELDS)}
	data["medical_history"] = [{k: row.get(k) for k in HISTORY_FIELDS} for row in pet.medical_history]
	return data


@frappe.whitelist(methods=["POST"])
def save_pet(data: dict | str):
	"""Create or update one of the caller's pets. Only whitelisted fields are written."""
	data = frappe.parse_json(data)
	if data.get("name"):
		pet = _get_own_pet(data["name"])
	else:
		pet = frappe.new_doc("Pet")
		pet.pet_owner = _current_owner()

	pet.update({k: data[k] for k in PET_FIELDS if k in data})
	if "medical_history" in data:
		pet.set(
			"medical_history",
			[{k: row.get(k) for k in HISTORY_FIELDS} for row in (data["medical_history"] or [])],
		)
	pet.save(ignore_permissions=True)
	return {"name": pet.name}


@frappe.whitelist(methods=["POST"])
def archive_pet(name: str):
	pet = _get_own_pet(name)
	pet.is_active = 0
	pet.save(ignore_permissions=True)
	return {"name": pet.name}
