# Copyright (c) 2026, Usama Abdullah and contributors
# For license information, please see license.txt

import frappe
from frappe.utils import cint

from sales_forge.utils.reports import col, date_range


def execute(filters=None):
	filters = frappe._dict(filters or {})
	start, end = date_range(filters)
	params = {"start": start, "end": end, "metres": cint(filters.get("min_metres"))}
	cond = " and v.sales_rep = %(rep)s" if filters.get("sales_rep") else ""
	params["rep"] = filters.get("sales_rep") or ""
	rows = frappe.db.sql(
		f"""select v.name, v.visit_date, v.check_in_time, v.sales_rep, v.outlet, v.outlet_name, v.gps_missing,
			v.distance_from_outlet, v.outcome, v.sales_order, v.sales_invoice, v.order_value
		from `tabSFA Visit` v
		where v.visit_date >= %(start)s and v.visit_date < %(end)s{cond}
		and (v.gps_missing = 1 or (v.within_geofence = 0 and v.distance_from_outlet >= %(metres)s))
		order by v.distance_from_outlet desc""",
		params,
		as_dict=True,
	)
	for r in rows:
		r.problem = "No GPS fix" if r.gps_missing else "Outside the geo-fence"
		r.order = r.sales_order or r.sales_invoice
	columns = [
		col("Visit", "name", "Link", 140, "SFA Visit"),
		col("Date", "visit_date", "Date", 95),
		col("Checked In", "check_in_time", "Datetime", 150),
		col("Rep", "sales_rep", "Link", 160, "SFA Sales Rep"),
		col("Outlet", "outlet_name", "Data", 180),
		col("Problem", "problem", "Data", 140),
		col("Metres Away", "distance_from_outlet", "Float", 100),
		col("Outcome", "outcome", "Data", 100),
		col("Order", "order", "Data", 140),
	]
	return columns, rows
