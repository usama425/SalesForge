frappe.ui.form.on("SFA Visit", {
	refresh(frm) {
		if (frm.doc.sales_order) frm.add_custom_button(__("Sales Order"), () => frappe.set_route("Form", "Sales Order", frm.doc.sales_order), __("View"));
		if (frm.doc.sales_invoice) frm.add_custom_button(__("Sales Invoice"), () => frappe.set_route("Form", "Sales Invoice", frm.doc.sales_invoice), __("View"));
		if (frm.doc.check_in_latitude) {
			frm.dashboard.set_headline(
				frm.doc.within_geofence
					? `${sales_forge.pill("Inside")} ${__("{0} m from the outlet", [flt(frm.doc.distance_from_outlet, 0)])}`
					: `${sales_forge.pill("Outside")} ${__("{0} m from the outlet", [flt(frm.doc.distance_from_outlet, 0)])}`
			);
		} else if (frm.doc.gps_missing) {
			frm.dashboard.set_headline(`<span class="sf-fail">${__("Checked in without a GPS fix")}</span>`);
		}
	},
});
