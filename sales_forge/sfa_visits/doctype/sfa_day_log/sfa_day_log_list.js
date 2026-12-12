frappe.listview_settings["SFA Day Log"] = {
	add_fields: ["status"],
	get_indicator(doc) {
		return sales_forge.indicator(doc.status);
	},
};
