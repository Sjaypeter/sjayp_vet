frappe.ui.form.on("Pet", {
	setup(frm) {
		frm.set_query("breed", () => ({ filters: { species: frm.doc.species } }));
	},
	species(frm) {
		frm.set_value("breed", null);
	},
});
