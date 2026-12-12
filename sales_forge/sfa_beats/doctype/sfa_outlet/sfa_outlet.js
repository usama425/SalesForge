frappe.ui.form.on("SFA Outlet", {
	refresh(frm) {
		if (frm.is_new()) return;
		if (frm.doc.status === "Prospect") {
			frm.add_custom_button(__("Approve and Make Customer"), () => frm.call("approve").then(() => frm.reload_doc())).addClass("btn-primary");
		}
		frm.add_custom_button(__("Visits"), () => frappe.set_route("List", "SFA Visit", { outlet: frm.doc.name }), __("View"));
		if (frm.doc.customer) frm.add_custom_button(__("Customer"), () => frappe.set_route("Form", "Customer", frm.doc.customer), __("View"));
		if (frm.doc.latitude && frm.doc.longitude) {
			frm.add_custom_button(__("Open in Maps"), () => window.open(`https://www.openstreetmap.org/?mlat=${frm.doc.latitude}&mlon=${frm.doc.longitude}#map=18/${frm.doc.latitude}/${frm.doc.longitude}`), __("View"));
		}
		frm.add_custom_button(__("Set Location Here"), () =>
			navigator.geolocation.getCurrentPosition(
				(p) => {
					frm.set_value("latitude", p.coords.latitude);
					frm.set_value("longitude", p.coords.longitude);
				},
				() => frappe.msgprint(__("The browser did not give a location."))
			)
		, __("Actions"));
	},
});
