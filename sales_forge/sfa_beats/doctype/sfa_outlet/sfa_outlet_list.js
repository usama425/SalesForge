frappe.listview_settings["SFA Outlet"] = {
	add_fields: ["status", "last_visit_date"],
	get_indicator(doc) {
		return sales_forge.indicator(doc.status);
	},
};
