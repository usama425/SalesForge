frappe.query_reports["SFA Geofence Exceptions"] = {
	filters: [
		{ fieldname: "from_date", label: __("From"), fieldtype: "Date", default: frappe.datetime.month_start(), reqd: 1 },
		{ fieldname: "to_date", label: __("To"), fieldtype: "Date", default: frappe.datetime.get_today(), reqd: 1 },
		{ fieldname: "sales_rep", label: __("Rep"), fieldtype: "Link", options: "SFA Sales Rep" },
		{ fieldname: "min_metres", label: __("At Least (metres away)"), fieldtype: "Int", default: 0 },
	],
};
