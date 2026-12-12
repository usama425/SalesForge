frappe.listview_settings["SFA Collection"] = {
	add_fields: ["status"],
	get_indicator(doc) {
		return doc.docstatus === 2 ? [__("Cancelled"), "gray"] : sales_forge.indicator(doc.status);
	},
};
