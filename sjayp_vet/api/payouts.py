import frappe

from sjayp_vet import payouts

ADMIN_ROLES = ("Platform Admin", "System Manager")
STAFF_ROLES = (*ADMIN_ROLES, "Vet Verifier")


@frappe.whitelist(methods=["POST"])
def run_now():
	frappe.only_for(ADMIN_ROLES)
	return payouts.create_payouts()


@frappe.whitelist(methods=["POST"])
def approve(payout: str):
	frappe.only_for(STAFF_ROLES)
	return payouts.approve(payout)


@frappe.whitelist(methods=["POST"])
def approve_all():
	frappe.only_for(STAFF_ROLES)
	return payouts.approve_all()


@frappe.whitelist(methods=["POST"])
def discard(payout: str, reason: str):
	frappe.only_for(STAFF_ROLES)
	return payouts.discard(payout, reason)


@frappe.whitelist(methods=["POST"])
def refresh(payout: str):
	frappe.only_for(STAFF_ROLES)
	return payouts.refresh(payout)
