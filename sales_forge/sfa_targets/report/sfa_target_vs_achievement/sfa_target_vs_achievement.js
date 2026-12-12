frappe.query_reports["SFA Target vs Achievement"] = {
	filters: [
		{ fieldname: "month", label: __("Month"), fieldtype: "Date", default: frappe.datetime.month_start(), reqd: 1 },
		{ fieldname: "sales_rep", label: __("Rep"), fieldtype: "Link", options: "SFA Sales Rep" },
	],
};
