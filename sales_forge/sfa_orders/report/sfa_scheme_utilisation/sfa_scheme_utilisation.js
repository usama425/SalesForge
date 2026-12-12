frappe.query_reports["SFA Scheme Utilisation"] = {
	filters: [
		{ fieldname: "active_only", label: __("Active Only"), fieldtype: "Check", default: 1 },
	],
};
