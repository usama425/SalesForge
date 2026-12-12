frappe.query_reports["SFA Travel Claims"] = {
	filters: [
		{ fieldname: "from_month", label: __("From Month"), fieldtype: "Date", default: frappe.datetime.add_months(frappe.datetime.month_start(), -2), reqd: 1 },
		{ fieldname: "to_month", label: __("To Month"), fieldtype: "Date", default: frappe.datetime.month_start(), reqd: 1 },
		{ fieldname: "sales_rep", label: __("Rep"), fieldtype: "Link", options: "SFA Sales Rep" },
	],
};
