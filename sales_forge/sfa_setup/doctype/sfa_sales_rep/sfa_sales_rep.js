frappe.ui.form.on("SFA Sales Rep", {
	refresh(frm) {
		if (frm.is_new()) return;
		frm.add_custom_button(__("Beats"), () => frappe.set_route("List", "SFA Beat", { sales_rep: frm.doc.name }), __("View"));
		frm.add_custom_button(__("Visits"), () => frappe.set_route("List", "SFA Visit", { sales_rep: frm.doc.name }), __("View"));
		frm.add_custom_button(__("Targets"), () => frappe.set_route("List", "SFA Target", { sales_rep: frm.doc.name }), __("View"));
		frm.add_custom_button(__("Use My Location as Start Point"), () =>
			navigator.geolocation.getCurrentPosition(
				(p) => {
					frm.set_value("home_latitude", p.coords.latitude);
					frm.set_value("home_longitude", p.coords.longitude);
				},
				() => frappe.msgprint(__("The browser did not give a location."))
			)
		, __("Actions"));
	},
});
