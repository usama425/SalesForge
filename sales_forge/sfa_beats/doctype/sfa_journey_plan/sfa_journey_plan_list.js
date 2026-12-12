frappe.listview_settings["SFA Journey Plan"] = {
	add_fields: ["status"],
	get_indicator(doc) {
		return sales_forge.indicator(doc.status);
	},
};
