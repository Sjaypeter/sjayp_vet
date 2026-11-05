const REVIEWER_ROLES = ["Vet Verifier", "Platform Admin", "System Manager"];

frappe.ui.form.on("Veterinarian", {
	refresh(frm) {
		if (frm.is_new() || !frappe.user.has_role(REVIEWER_ROLES)) return;

		const group = __("Verification");
		const status = frm.doc.verification_status;
		const call = (method, args = {}) =>
			frappe
				.call({
					method: `sjayp_vet.api.verification.${method}`,
					args: { vet: frm.doc.name, ...args },
					freeze: true,
				})
				.then(() => frm.reload_doc());
		const withReason = (method, title) =>
			frappe.prompt(
				{ fieldname: "reason", fieldtype: "Small Text", label: __("Reason"), reqd: 1 },
				({ reason }) => call(method, { reason }),
				title
			);

		if (status === "Submitted") {
			frm.add_custom_button(__("Start Review"), () => call("start_review"), group);
		}
		if (["Under Review", "Approved", "Suspended"].includes(status)) {
			frm.add_custom_button(__("Verify Bank Account"), () => call("verify_bank"), group);
		}
		if (status === "Under Review") {
			frm.add_custom_button(__("Approve"), () => call("approve"), group);
		}
		if (["Submitted", "Under Review"].includes(status)) {
			frm.add_custom_button(
				__("Reject"),
				() => withReason("reject", __("Reject application")),
				group
			);
		}
		if (status === "Approved") {
			frm.add_custom_button(
				__("Suspend"),
				() => withReason("suspend", __("Suspend vet")),
				group
			);
		}
		if (status === "Suspended") {
			frm.add_custom_button(__("Reinstate"), () => call("reinstate"), group);
		}
	},
});
