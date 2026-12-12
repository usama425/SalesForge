frappe.ui.form.on("SFA Incentive Statement", {
	refresh(frm) {
		if (frm.doc.status === "Draft" && !frm.is_new()) frm.add_custom_button(__("Approve"), () => frm.call("approve").then(() => frm.reload_doc())).addClass("btn-primary");
		if (frm.doc.status === "Approved") frm.add_custom_button(__("Mark Paid"), () => frm.call("mark_paid").then(() => frm.reload_doc())).addClass("btn-primary");
		if (frm.doc.gated) frm.dashboard.add_comment(__("No payout: the strike rate was below the plan's gate."), "red", true);
	},
});
