# Copyright (c) 2026, Usama Abdullah and contributors
# For license information, please see license.txt

import frappe
from frappe.utils import add_days, cint, getdate

from sales_forge.utils.beats import days_since
from sales_forge.utils.reports import col
from sales_forge.utils.settings import today


def execute(filters=None):
	filters = frappe._dict(filters or {})
	day = getdate(today())
	limit = add_days(day, -cint(filters.get("days") or 30))
	query = {"status": "Active"}
	for k in ("territory", "beat"):
		if filters.get(k):
			query[k] = filters[k]
	rows = []
	for o in frappe.get_all(
		"SFA Outlet",
		filters=query,
		fields=[
			"name",
			"outlet_name",
			"outlet_class",
			"territory",
			"beat",
			"last_visit_date",
			"last_order_date",
			"average_order",
			"phone",
			"currency",
		],
	):
		if o.last_visit_date and getdate(o.last_visit_date) > limit:
			continue
		o.days = days_since(getdate(o.last_visit_date) if o.last_visit_date else None, day)
		o.rep = frappe.db.get_value("SFA Beat", o.beat, "sales_rep") if o.beat else None
		rows.append(o)
	rows.sort(key=lambda r: (r.days is not None, -(r.days or 0)))
	columns = [
		col("Outlet", "name", "Link", 110, "SFA Outlet"),
		col("Name", "outlet_name", "Data", 200),
		col("Class", "outlet_class", "Data", 60),
		col("Territory", "territory", "Link", 130, "Territory"),
		col("Beat", "beat", "Link", 130, "SFA Beat"),
		col("Rep", "rep", "Link", 160, "SFA Sales Rep"),
		col("Last Visit", "last_visit_date", "Date", 95),
		col("Days", "days", "Int", 65),
		col("Last Order", "last_order_date", "Date", 95),
		col("Average Order", "average_order", "Currency", 115, "currency"),
		col("Phone", "phone", "Data", 110),
		{"fieldname": "currency", "fieldtype": "Link", "options": "Currency", "hidden": 1},
	]
	return columns, rows
