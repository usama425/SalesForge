frappe.listview_settings["SFA Incentive Statement"] = {
	add_fields: ["status"],
	get_indicator(doc) {
		return sales_forge.indicator(doc.status);
	},
};
