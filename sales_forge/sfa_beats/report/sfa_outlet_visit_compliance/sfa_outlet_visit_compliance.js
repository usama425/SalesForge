frappe.query_reports["SFA Outlet Visit Compliance"] = {
	filters: [
		{ fieldname: "month", label: __("Month"), fieldtype: "Date", default: frappe.datetime.month_start(), reqd: 1 },
		{ fieldname: "territory", label: __("Territory"), fieldtype: "Link", options: "Territory" },
		{ fieldname: "outlet_class", label: __("Class"), fieldtype: "Link", options: "SFA Outlet Class" },
		{ fieldname: "below", label: __("Only Below (%)"), fieldtype: "Percent" },
	],
};
