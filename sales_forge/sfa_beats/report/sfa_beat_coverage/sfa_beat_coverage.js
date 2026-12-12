frappe.query_reports["SFA Beat Coverage"] = {
	filters: [
		{ fieldname: "from_date", label: __("From"), fieldtype: "Date", default: frappe.datetime.month_start(), reqd: 1 },
		{ fieldname: "to_date", label: __("To"), fieldtype: "Date", default: frappe.datetime.get_today(), reqd: 1 },
		{ fieldname: "sales_rep", label: __("Rep"), fieldtype: "Link", options: "SFA Sales Rep" },
		{ fieldname: "group_by", label: __("Group By"), fieldtype: "Select", options: "Rep\nBeat\nDay", default: "Rep" },
	],
};
