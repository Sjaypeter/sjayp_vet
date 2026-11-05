import frappe

REVIEWER_ROLES = ("Vet Verifier", "Platform Admin", "System Manager")


def _vet_for_review(vet):
	frappe.only_for(REVIEWER_ROLES)
	return frappe.get_doc("Veterinarian", vet)


def _save(doc):
	doc.save(ignore_permissions=True)
	return {"verification_status": doc.verification_status, "account_name": doc.account_name}


@frappe.whitelist(methods=["POST"])
def start_review(vet: str):
	doc = _vet_for_review(vet)
	doc.transition("start_review")
	return _save(doc)


@frappe.whitelist(methods=["POST"])
def verify_bank(vet: str):
	doc = _vet_for_review(vet)
	doc.ensure_paystack_recipient()
	return _save(doc)


@frappe.whitelist(methods=["POST"])
def approve(vet: str):
	doc = _vet_for_review(vet)
	doc.approve()
	return _save(doc)


@frappe.whitelist(methods=["POST"])
def reject(vet: str, reason: str):
	doc = _vet_for_review(vet)
	doc.reject(reason)
	return _save(doc)


@frappe.whitelist(methods=["POST"])
def suspend(vet: str, reason: str):
	doc = _vet_for_review(vet)
	doc.suspend(reason)
	return _save(doc)


@frappe.whitelist(methods=["POST"])
def reinstate(vet: str):
	doc = _vet_for_review(vet)
	doc.reinstate()
	return _save(doc)
