const PAYOUT_COLORS = { Draft: "gray", Queued: "orange", Paid: "green", Failed: "red" };

frappe.listview_settings["Vet Payout"] = {
	get_indicator(doc) {
		return [__(doc.status), PAYOUT_COLORS[doc.status] || "gray", `status,=,${doc.status}`];
	},
	onload(listview) {
		if (!frappe.user.has_role(["Platform Admin", "System Manager"])) return;
		listview.page.add_inner_button(__("Run payouts now"), () =>
			frappe.confirm(__("Pay every vet who has Due consultations now?"), () =>
				frappe
					.call({ method: "sjayp_vet.api.payouts.run_now", freeze: true })
					.then((r) => {
						frappe.show_alert({
							message: __("{0} payout(s) created", [(r.message || []).length]),
							indicator: "green",
						});
						listview.refresh();
					})
			)
		);
	},
};
