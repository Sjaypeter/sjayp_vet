import frappe
from frappe import _
from frappe.rate_limiter import rate_limit
from frappe.utils import cint, today

from sjayp_vet import booking
from sjayp_vet.constants import NIGERIAN_STATES

PUBLIC_FIELDS = ("name", "full_name", "photo", "bio", "years_of_experience", "rating_avg", "rating_count")
PUBLIC_FILTERS = {
	"verification_status": "Approved",
	"is_accepting_bookings": 1,
	"bank_details_changed": 0,
	"licence_expiry": [">", today()],
	"google_status": "Connected",
}


def _children(names):
	out = {name: {"species": [], "specialties": [], "fees": []} for name in names}
	child_filters = {"parent": ["in", names], "parenttype": "Veterinarian"}
	for row in frappe.get_all("Vet Species Item", filters=child_filters, fields=["parent", "species"]):
		out[row.parent]["species"].append(row.species)
	for row in frappe.get_all("Vet Specialty Item", filters=child_filters, fields=["parent", "specialty"]):
		out[row.parent]["specialties"].append(row.specialty)
	for row in frappe.get_all(
		"Vet Fee", filters=child_filters, fields=["parent", "consultation_type", "fee"]
	):
		out[row.parent]["fees"].append({"consultation_type": row.consultation_type, "fee": row.fee})
	return out


def _public_vets(name=None):
	filters = {**PUBLIC_FILTERS, "licence_expiry": [">", today()]}
	if name:
		filters["name"] = name
	vets = frappe.get_all(
		"Veterinarian", filters=filters, fields=list(PUBLIC_FIELDS), order_by="rating_avg desc, full_name asc"
	)
	children = _children([v.name for v in vets]) if vets else {}
	return [{**v, **children[v.name]} for v in vets]


# Security review: public directory of approved vets, fixed public field list only.
@frappe.whitelist(allow_guest=True)  # nosemgrep
@rate_limit(limit=120, seconds=60)
def list_vets(
	species: str | None = None,
	specialty: str | None = None,
	consultation_type: str | None = None,
	page: int = 1,
	page_length: int = 20,
):
	vets = [
		v
		for v in _public_vets()
		if (not species or species in v["species"])
		and (not specialty or specialty in v["specialties"])
		and (not consultation_type or any(f["consultation_type"] == consultation_type for f in v["fees"]))
	]
	page_length = min(max(cint(page_length), 1), 50)
	start = (max(cint(page), 1) - 1) * page_length
	return vets[start : start + page_length]


# Security review: public profile of one approved vet, fixed public field list only.
@frappe.whitelist(allow_guest=True)  # nosemgrep
@rate_limit(limit=120, seconds=60)
def get_vet(vet: str):
	vets = _public_vets(vet)
	if not vets:
		frappe.throw(_("This vet isn't available."), frappe.DoesNotExistError)
	return vets[0]


# Security review: free slot times for an approved vet; reveals no booking details.
@frappe.whitelist(allow_guest=True)  # nosemgrep
@rate_limit(limit=120, seconds=60)
def get_slots(vet: str, consultation_type: str, date: str):
	if not _public_vets(vet):
		frappe.throw(_("This vet isn't available."), frappe.DoesNotExistError)
	vet_doc = frappe.get_doc("Veterinarian", vet)
	return [
		{"start": str(start), "end": str(end)}
		for start, end in booking.generate_slots(vet_doc, consultation_type, date)
	]


# Security review: public reference lists (species, breeds, consultation types); no personal data.
@frappe.whitelist(allow_guest=True)  # nosemgrep
def reference_data():
	return {
		"species": frappe.get_all("Species", pluck="name", order_by="name"),
		"breeds": frappe.get_all("Breed", fields=["name", "breed_name", "species"], order_by="breed_name"),
		"specialties": frappe.get_all("Vet Specialty", pluck="name", order_by="name"),
		"consultation_types": frappe.get_all(
			"Consultation Type",
			filters={"is_active": 1},
			fields=[
				"name",
				"duration_minutes",
				"requires_pet",
				"requires_parent_consult",
				"min_fee",
				"max_fee",
				"description",
			],
			order_by="duration_minutes desc",
		),
		"states": list(NIGERIAN_STATES),
	}
