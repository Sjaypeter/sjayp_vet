frappe.ui.form.on("Teleconsultation", {
	refresh(frm) {
		if (frm.is_new() || !frappe.user.has_role("Veterinarian")) return;

		const status = frm.doc.status;
		const consult = frm.doc.name;
		const actions = __("Actions");
		const records = __("Records");
		const call = (method) =>
			frappe
				.call({
					method: `sjayp_vet.api.clinical.${method}`,
					args: { consult },
					freeze: true,
				})
				.then(() => frm.reload_doc());

		if (["Confirmed", "In Progress"].includes(status)) {
			frm.add_custom_button(__("Join Call"), () =>
				frappe
					.call({ method: "sjayp_vet.api.consult.join", args: { consult } })
					.then((r) => window.open(r.message.meet_url, "_blank", "noopener"))
			);
		}
		if (status === "Confirmed") {
			frm.add_custom_button(__("Start Consultation"), () => call("start_consult"), actions);
			frm.add_custom_button(
				__("Cancel (vet)"),
				() =>
					frappe.prompt(
						{
							fieldname: "reason",
							fieldtype: "Small Text",
							label: __("Reason"),
							reqd: 1,
						},
						({ reason }) =>
							frappe
								.call({
									method: "sjayp_vet.api.booking.vet_cancel",
									args: { consult, reason },
									freeze: true,
								})
								.then(() => frm.reload_doc()),
						__("Cancel consultation")
					),
				actions
			);
		}
		if (status === "In Progress") {
			frm.add_custom_button(__("End Call"), () => call("end_consult"), actions);
		}
		if (["In Progress", "Awaiting Notes"].includes(status)) {
			frm.add_custom_button(__("Complete"), () => call("complete_consult"), actions);
		}
		if (["In Progress", "Awaiting Notes", "Completed"].includes(status)) {
			frm.add_custom_button(
				__("Clinical Notes"),
				() =>
					frappe
						.call({ method: "sjayp_vet.api.clinical.open_note", args: { consult } })
						.then((r) => frappe.set_route("Form", "Consult Note", r.message)),
				records
			);
			frm.add_custom_button(
				__("New Prescription"),
				() => frappe.new_doc("Vet Prescription", { consult }),
				records
			);
			frm.add_custom_button(
				__("New Referral"),
				() => frappe.new_doc("Referral", { consult }),
				records
			);
		}
	},
});
