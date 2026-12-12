frappe.ui.form.on("SFA Target", {
	refresh(frm) {
		if (frm.is_new()) return;
		frm.add_custom_button(__("Recalculate"), () => frm.save());
		if (frm.doc.incentive_plan) {
			frm.add_custom_button(__("Incentive Statement"), () => frm.call("make_incentive_statement").then((r) => frappe.set_route("Form", "SFA Incentive Statement", r.message)), __("Create"));
		}
		const bar = (label, a, t) => {
			if (!t) return "";
			const pct = (100 * flt(a)) / t;
			return `<div style="margin:4px 0">${sales_forge.e(label)}: <b>${flt(pct, 0)}%</b><div class="sf-progress ${pct >= 100 ? "green" : pct < 70 ? "red" : "orange"}"><div style="width:${Math.min(100, pct)}%"></div></div></div>`;
		};
		frm.dashboard.set_headline(
			`<div style="min-width:320px">${bar(__("Revenue"), frm.doc.revenue_achieved, frm.doc.revenue_target)}${bar(__("Visits"), frm.doc.visits_achieved, frm.doc.visits_target)}${bar(__("New outlets"), frm.doc.new_outlets_achieved, frm.doc.new_outlets_target)}${bar(__("Collections"), frm.doc.collection_achieved, frm.doc.collection_target)}</div>`
		);
	},
});
