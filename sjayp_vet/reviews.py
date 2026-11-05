"""Owner ratings of finished consults, and each vet's published average."""

import frappe
from frappe import _
from frappe.utils import cint, getdate

TC = "Teleconsultation"
REVIEWABLE = ("Completed", "Closed")
MAX_COMMENT = 1000
PUBLIC_LIMIT = 10


def submit(owner, consult_name, rating, comment=None):
	consult = frappe.db.get_value(TC, consult_name, ["name", "pet_owner", "vet", "status"], as_dict=True)
	if not consult or consult.pet_owner != owner:
		frappe.throw(_("Not permitted."), frappe.PermissionError)
	if consult.status not in REVIEWABLE:
		frappe.throw(_("You can rate a consultation once it is completed."))
	if frappe.db.exists("Vet Review", consult.name):
		frappe.throw(_("You have already rated this consultation."))
	review = frappe.get_doc(
		{
			"doctype": "Vet Review",
			"consult": consult.name,
			"vet": consult.vet,
			"pet_owner": owner,
			"rating": cint(rating),
			"comment": (comment or "").strip(),
			"is_published": 1,
		}
	).insert(ignore_permissions=True)
	return {"name": review.name, "rating": review.rating}


def validate_review(doc, method=None):
	if not 1 <= cint(doc.rating) <= 5:
		frappe.throw(_("Choose a rating from 1 to 5 stars."))
	if len(doc.comment or "") > MAX_COMMENT:
		frappe.throw(_("Comments can be up to {0} characters.").format(MAX_COMMENT))


def on_review_change(doc, method=None):
	refresh_rating(doc.vet)


def on_review_trash(doc, method=None):
	refresh_rating(doc.vet, exclude=doc.name)


def refresh_rating(vet, exclude=None):
	filters = {"vet": vet, "is_published": 1}
	if exclude:
		filters["name"] = ["!=", exclude]
	ratings = frappe.get_all("Vet Review", filters=filters, pluck="rating")
	average = round(sum(ratings) / len(ratings), 1) if ratings else 0
	frappe.db.set_value(
		"Veterinarian", vet, {"rating_avg": average, "rating_count": len(ratings)}, update_modified=False
	)


def public_reviews(vet):
	info = frappe.db.get_value(
		"Veterinarian", vet, ["verification_status", "rating_avg", "rating_count"], as_dict=True
	)
	if not info or info.verification_status != "Approved":
		return {"rating_avg": 0, "rating_count": 0, "reviews": []}
	rows = frappe.get_all(
		"Vet Review",
		filters={"vet": vet, "is_published": 1},
		fields=["rating", "comment", "pet_owner", "creation"],
		order_by="creation desc",
		limit=PUBLIC_LIMIT,
	)
	owners = {r.pet_owner for r in rows}
	names = (
		dict(
			frappe.get_all(
				"Pet Owner",
				filters={"name": ["in", list(owners)]},
				fields=["name", "full_name"],
				as_list=True,
			)
		)
		if owners
		else {}
	)
	return {
		"rating_avg": info.rating_avg or 0,
		"rating_count": info.rating_count or 0,
		"reviews": [
			{
				"rating": r.rating,
				"comment": r.comment,
				"author": ((names.get(r.pet_owner) or "").split() or [_("Pet owner")])[0],
				"date": getdate(r.creation).isoformat(),
			}
			for r in rows
		],
	}
