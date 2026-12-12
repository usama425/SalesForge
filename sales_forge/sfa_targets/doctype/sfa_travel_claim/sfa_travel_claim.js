frappe.ui.form.on("SFA Travel Claim", {
	refresh(frm) {
		if (frm.doc.docstatus === 0 && !frm.is_new()) frm.add_custom_button(__("Refresh Days"), () => frm.call("refresh_days").then(() => frm.reload_doc()));
	},
});
