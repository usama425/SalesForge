frappe.ui.form.on("SFA Cash Deposit", {
	refresh(frm) {
		if (frm.doc.docstatus === 0 && !frm.is_new()) {
			frm.add_custom_button(__("Add All Cash in Hand"), () => frm.call("fill_cash").then(() => frm.reload_doc()));
		}
		if (frm.doc.docstatus === 1 && !frm.doc.verified_by) {
			frm.add_custom_button(__("Verify Deposit"), () => frm.call("verify").then(() => frm.reload_doc())).addClass("btn-primary");
		}
	},
});
