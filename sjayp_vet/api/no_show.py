import frappe

from sjayp_vet import no_shows

STAFF_ROLES = ("Vet Verifier", "Platform Admin", "System Manager")


@frappe.whitelist(methods=["POST"])
def decide(consult: str, decision: str, note: str | None = None):
	frappe.only_for(STAFF_ROLES)
	return no_shows.decide(consult, decision, note)
