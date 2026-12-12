frappe.ui.form.on("SFA Scheme", {
	refresh(frm) {
		if (frm.doc.budget) {
			const pct = Math.min(100, (100 * flt(frm.doc.value_given)) / frm.doc.budget);
			frm.dashboard.set_headline(`${__("Budget used")} ${flt(pct, 0)}%<div class="sf-progress ${pct >= 90 ? "red" : ""}" style="margin-top:6px"><div style="width:${pct}%"></div></div>`);
		}
	},
});
