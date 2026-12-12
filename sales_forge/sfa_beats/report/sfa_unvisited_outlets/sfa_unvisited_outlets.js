frappe.query_reports["SFA Unvisited Outlets"] = {
	filters: [
		{ fieldname: "days", label: __("Not Visited for (days)"), fieldtype: "Int", default: 30 },
		{ fieldname: "territory", label: __("Territory"), fieldtype: "Link", options: "Territory" },
		{ fieldname: "beat", label: __("Beat"), fieldtype: "Link", options: "SFA Beat" },
	],
};
