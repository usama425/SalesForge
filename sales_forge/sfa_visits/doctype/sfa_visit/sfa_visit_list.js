frappe.listview_settings["SFA Visit"] = {
	add_fields: ["status", "outcome", "within_geofence"],
	get_indicator(doc) {
		if (doc.status === "Open") return [__("Open"), "orange", "status,=,Open"];
		return doc.outcome ? sales_forge.indicator(doc.outcome, "outcome") : [__("Completed"), "green"];
	},
};
