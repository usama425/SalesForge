frappe.ui.form.on("SalesForge Settings", {
	setup(frm) {
		frm.set_query("cash_account", () => ({ filters: { company: frm.doc.company, is_group: 0, account_type: ["in", ["Cash", "Bank"]] } }));
		frm.set_query("bank_account", () => ({ filters: { company: frm.doc.company, is_group: 0, account_type: "Bank" } }));
		frm.set_query("default_warehouse", () => ({ filters: { company: frm.doc.company, is_group: 0 } }));
	},
	refresh(frm) {
		frm.add_custom_button(__("Load Demo Data"), () =>
			frappe.confirm(__("Create demo products, reps, outlets, beats, schemes and three weeks of field work?"), () =>
				frappe.call({ method: "sales_forge.api.load_demo", freeze: true, freeze_message: __("Creating demo data...") }).then((r) => frappe.msgprint(r.message))
			)
		);
		frm.add_custom_button(__("Make Journey Plans"), () =>
			frappe.call({ method: "sales_forge.api.make_journey_plans", freeze: true }).then((r) => frappe.show_alert({ message: __("{0} plan(s) made", [r.message]), indicator: "green" }))
		);
		frm.add_custom_button(__("Run Nightly Jobs Now"), () =>
			frappe.call({ method: "sales_forge.api.run_daily", freeze: true }).then(() => frappe.show_alert({ message: __("Done"), indicator: "green" }))
		);
	},
});
