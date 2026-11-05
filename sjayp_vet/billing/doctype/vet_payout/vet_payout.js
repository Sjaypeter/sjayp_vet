frappe.ui.form.on("Vet Payout", {
	refresh(frm) {
		const staff = frappe.user.has_role(["Vet Verifier", "Platform Admin", "System Manager"]);
		if (staff && ["Draft", "Queued"].includes(frm.doc.status)) {
			frm.add_custom_button(__("Check transfer status"), () =>
				frappe
					.call({
						method: "sjayp_vet.api.payouts.refresh",
						args: { payout: frm.doc.name },
						freeze: true,
					})
					.then(() => frm.reload_doc())
			);
		}
		if (frm.doc.failure_reason && ["Queued", "Failed"].includes(frm.doc.status)) {
			frm.dashboard.set_headline(
				frappe.utils.escape_html(frm.doc.failure_reason),
				frm.doc.status === "Failed" ? "red" : "orange"
			);
		}
	},
});
