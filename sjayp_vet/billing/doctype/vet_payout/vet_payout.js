const PAYOUT_STAFF = ["Vet Verifier", "Platform Admin", "System Manager"];

frappe.ui.form.on("Vet Payout", {
	refresh(frm) {
		const { status, failure_reason } = frm.doc;
		if (failure_reason && ["Queued", "Failed", "Cancelled"].includes(status)) {
			frm.dashboard.set_headline(
				frappe.utils.escape_html(failure_reason),
				status === "Queued" ? "orange" : "red"
			);
		}
		if (!frappe.user.has_role(PAYOUT_STAFF)) return;

		const call = (method, args = {}) =>
			frappe
				.call({
					method: `sjayp_vet.api.payouts.${method}`,
					args: { payout: frm.doc.name, ...args },
					freeze: true,
				})
				.then(() => frm.reload_doc());

		if (status === "Draft") {
			frm.add_custom_button(__("Approve and send"), () =>
				frappe.confirm(
					__("Send {0} to {1} now?", [
						format_currency(frm.doc.total, "NGN"),
						frappe.utils.escape_html(frm.doc.vet_name || frm.doc.vet),
					]),
					() => call("approve")
				)
			).addClass("btn-primary");
			frm.add_custom_button(__("Discard"), () =>
				frappe.prompt(
					{ fieldname: "reason", fieldtype: "Small Text", label: __("Reason"), reqd: 1 },
					({ reason }) => call("discard", { reason }),
					__("Discard payout")
				)
			);
		}
		if (["Approved", "Queued"].includes(status)) {
			frm.add_custom_button(__("Check transfer status"), () => call("refresh"));
		}
	},
});
