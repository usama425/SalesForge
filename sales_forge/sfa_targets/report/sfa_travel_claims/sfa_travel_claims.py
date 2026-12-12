# Copyright (c) 2026, Usama Abdullah and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.utils import flt

from sales_forge.utils.reports import col
from sales_forge.utils.targets import month_bounds


def execute(filters=None):
	filters = frappe._dict(filters or {})
	start = month_bounds(filters.get("from_month"))[0]
	end = month_bounds(filters.get("to_month"))[1]
	query = {"month": ["between", [start, end]], "docstatus": ["<", 2]}
	if filters.get("sales_rep"):
		query["sales_rep"] = filters.sales_rep
	rows = frappe.get_all(
		"SFA Travel Claim",
		filters=query,
		fields=[
			"name",
			"sales_rep",
			"month",
			"total_km",
			"rate",
			"total_amount",
			"docstatus",
			"approved_by",
			"currency",
		],
		order_by="month desc, sales_rep",
	)
	for r in rows:
		r.days = frappe.db.count("SFA Travel Claim Day", {"parent": r.name, "parenttype": "SFA Travel Claim"})
		r.status = _("Approved") if r.docstatus == 1 else _("Draft")
		r.per_day = round(flt(r.total_km) / r.days, 1) if r.days else 0
	columns = [
		col("Claim", "name", "Link", 140, "SFA Travel Claim"),
		col("Rep", "sales_rep", "Link", 170, "SFA Sales Rep"),
		col("Month", "month", "Date", 95),
		col("Days", "days", "Int", 60),
		col("Km", "total_km", "Float", 80),
		col("Km / Day", "per_day", "Float", 80),
		col("Rate", "rate", "Currency", 80, "currency"),
		col("Amount", "total_amount", "Currency", 120, "currency"),
		col("Status", "status", "Data", 90),
		col("Approved by", "approved_by", "Link", 150, "User"),
		{"fieldname": "currency", "fieldtype": "Link", "options": "Currency", "hidden": 1},
	]
	return columns, rows
