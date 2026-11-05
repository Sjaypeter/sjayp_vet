const PAYOUT_COLORS = {
	Draft: "gray",
	Approved: "blue",
	Queued: "orange",
	Paid: "green",
	Failed: "red",
	Cancelled: "gray",
};

frappe.listview_settings["Vet Payout"] = {
	get_indicator(doc) {
		return [__(doc.status), PAYOUT_COLORS[doc.status] || "gray", `status,=,${doc.status}`];
	},
	onload(listview) {
		const done = (message) => {
			frappe.show_alert({ message, indicator: "green" });
			listview.refresh();
		};
		if (frappe.user.has_role(["Vet Verifier", "Platform Admin", "System Manager"])) {
			listview.page.add_inner_button(__("Approve all drafts"), () =>
				frappe.confirm(__("Approve and send every Draft payout now?"), () =>
					frappe
						.call({ method: "sjayp_vet.api.payouts.approve_all", freeze: true })
						.then((r) =>
							done(
								__("{0} payout(s) processed", [
									Object.keys(r.message || {}).length,
								])
							)
						)
				)
			);
		}
		if (frappe.user.has_role(["Platform Admin", "System Manager"])) {
			listview.page.add_inner_button(__("Create this week's drafts"), () =>
				frappe
					.call({ method: "sjayp_vet.api.payouts.run_now", freeze: true })
					.then((r) =>
						done(__("{0} draft payout(s) created", [(r.message || []).length]))
					)
			);
		}
	},
};
