const CHAT_STATUSES = ["Confirmed", "In Progress", "Awaiting Notes", "Completed", "Closed"];
const MESSAGE_EVENT = "sjayp_vet_message";
const NO_SHOW_HELP = {
	"Owner No-Show": __("No refund. The vet is paid."),
	"Vet No-Show": __("Full refund to the owner. The vet is not paid and gets a strike."),
	"Consult Happened": __(
		"Back to Awaiting Notes so the vet can write the notes and complete it."
	),
};

frappe.ui.form.on("Teleconsultation", {
	refresh(frm) {
		if (frm.is_new()) return;
		const status = frm.doc.status;
		const isVet = frappe.user.has_role("Veterinarian");
		const isStaff = frappe.user.has_role(["Vet Verifier", "Platform Admin", "System Manager"]);

		if ((isVet || isStaff) && CHAT_STATUSES.includes(status)) {
			frm.add_custom_button(__("Messages"), () => open_chat(frm));
		}
		if (isStaff && status === "No-Show Review") {
			frm.dashboard.set_headline(
				__("The call didn't start on time. Check the join log and decide the outcome."),
				"orange"
			);
			frm.add_custom_button(__("Decide No-Show"), () => decide_no_show(frm)).addClass(
				"btn-primary"
			);
		}
		if (isVet) add_vet_actions(frm, status);
	},
});

function add_vet_actions(frm, status) {
	const consult = frm.doc.name;
	const actions = __("Actions");
	const records = __("Records");
	const call = (method) =>
		frappe
			.call({ method: `sjayp_vet.api.clinical.${method}`, args: { consult }, freeze: true })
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
						description: __(
							"The owner is refunded in full and a strike is added to your account."
						),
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
}

function decide_no_show(frm) {
	const { owner_joined_at, vet_joined_at, scheduled_start } = frm.doc;
	const joined = (value) => (value ? frappe.datetime.str_to_user(value) : __("Did not join"));
	let suggested = "";
	if (owner_joined_at && vet_joined_at) suggested = "Consult Happened";
	else if (vet_joined_at) suggested = "Owner No-Show";
	else if (owner_joined_at) suggested = "Vet No-Show";

	const dialog = new frappe.ui.Dialog({
		title: __("No-show decision"),
		fields: [
			{
				fieldtype: "HTML",
				fieldname: "log",
				options: `<table class="table table-bordered small">
					<tr><th>${__("Scheduled")}</th><td>${frappe.datetime.str_to_user(scheduled_start)}</td></tr>
					<tr><th>${__("Owner joined")}</th><td>${joined(owner_joined_at)}</td></tr>
					<tr><th>${__("Vet joined")}</th><td>${joined(vet_joined_at)}</td></tr>
				</table>`,
			},
			{
				fieldtype: "Select",
				fieldname: "decision",
				label: __("Decision"),
				reqd: 1,
				options: ["", ...Object.keys(NO_SHOW_HELP)],
				default: suggested,
				description: NO_SHOW_HELP[suggested] || "",
				onchange() {
					dialog.set_df_property(
						"decision",
						"description",
						NO_SHOW_HELP[this.get_value()] || ""
					);
				},
			},
			{ fieldtype: "Small Text", fieldname: "note", label: __("Note (kept on the record)") },
		],
		primary_action_label: __("Apply"),
		primary_action({ decision, note }) {
			frappe
				.call({
					method: "sjayp_vet.api.no_show.decide",
					args: { consult: frm.doc.name, decision, note },
					freeze: true,
				})
				.then(() => {
					dialog.hide();
					frm.reload_doc();
				});
		},
	});
	dialog.show();
}

function open_chat(frm) {
	let viewerRole = "Vet";
	const dialog = new frappe.ui.Dialog({
		title: __("Messages · {0}", [frm.doc.name]),
		size: "large",
		fields: [
			{ fieldtype: "HTML", fieldname: "thread" },
			{ fieldtype: "Small Text", fieldname: "body", label: __("Message") },
		],
		primary_action_label: __("Send"),
		primary_action({ body }) {
			if (!body || !body.trim()) return;
			frappe
				.call({ method: "sjayp_vet.api.chat.send", args: { consult: frm.doc.name, body } })
				.then(() => {
					dialog.set_value("body", "");
					load();
				});
		},
	});

	const bubble = (m) => {
		const mine = m.sender_role === viewerRole;
		const attachment = m.attachment
			? `<div><a href="${encodeURI(m.attachment)}" target="_blank" rel="noopener">${__(
					"Open attachment"
			  )}</a></div>`
			: "";
		return `<div style="text-align:${mine ? "right" : "left"};margin:6px 0">
			<div style="display:inline-block;max-width:75%;text-align:left;padding:8px 10px;border-radius:8px;background:${
				mine ? "var(--blue-50)" : "var(--gray-100)"
			}">
				<div class="text-muted small">${frappe.utils.escape_html(
					m.sender_role
				)} · ${frappe.datetime.str_to_user(m.creation)}</div>
				<div style="white-space:pre-wrap">${frappe.utils.escape_html(m.body || "")}</div>${attachment}
			</div>
		</div>`;
	};

	const render = (data) => {
		viewerRole = data.role;
		const body = data.messages.length
			? data.messages.map(bubble).join("")
			: `<p class="text-muted">${__("No messages yet.")}</p>`;
		const note = data.open
			? ""
			: `<p class="text-muted small">${__(
					"Messaging is closed for this consultation."
			  )}</p>`;
		const wrapper = dialog.fields_dict.thread.$wrapper;
		wrapper.html(
			`<div class="sjv-thread" style="max-height:50vh;overflow:auto">${body}</div>${note}`
		);
		const box = wrapper.find(".sjv-thread")[0];
		if (box) box.scrollTop = box.scrollHeight;
	};

	const load = () =>
		frappe
			.call({ method: "sjayp_vet.api.chat.messages", args: { consult: frm.doc.name } })
			.then((r) => render(r.message));

	const onMessage = (data) => {
		if (data.consult === frm.doc.name) load();
	};
	frappe.realtime.on(MESSAGE_EVENT, onMessage);
	dialog.onhide = () => frappe.realtime.off(MESSAGE_EVENT, onMessage);
	load();
	dialog.show();
}
