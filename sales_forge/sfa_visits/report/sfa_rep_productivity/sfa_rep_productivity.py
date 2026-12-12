# Copyright (c) 2026, Usama Abdullah and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.utils import cint, flt

from sales_forge.utils import kpis
from sales_forge.utils.reports import col, date_range


def execute(filters=None):
	filters = frappe._dict(filters or {})
	start, end = date_range(filters)
	params = {"start": start, "end": end}
	cond = ""
	if filters.get("sales_rep"):
		cond += " and v.sales_rep = %(rep)s"
		params["rep"] = filters.sales_rep
	if filters.get("territory"):
		cond += " and r.territory = %(territory)s"
		params["territory"] = filters.territory
	rows = frappe.db.sql(
		f"""select v.sales_rep, r.rep_name, r.territory, count(*) as visits, sum(v.outcome = 'Order') as productive,
			sum(v.order_lines) as lines, sum(v.order_value) as order_value, sum(v.collected_amount) as collected,
			avg(v.duration_minutes) as avg_minutes, sum(v.within_geofence = 0 and v.gps_missing = 0) as outside,
			sum(v.unplanned) as unplanned, count(distinct v.visit_date) as days
		from `tabSFA Visit` v join `tabSFA Sales Rep` r on r.name = v.sales_rep
		where v.status = 'Completed' and v.visit_date >= %(start)s and v.visit_date < %(end)s{cond}
		group by v.sales_rep, r.rep_name, r.territory order by order_value desc""",
		params,
		as_dict=True,
	)
	currency = frappe.db.get_single_value("SalesForge Settings", "currency")
	for r in rows:
		r.strike_rate = kpis.strike_rate(cint(r.productive), cint(r.visits))
		r.lines_per_call = kpis.lines_per_call(cint(r.lines), cint(r.productive))
		r.average_order = kpis.average(flt(r.order_value), cint(r.productive))
		r.visits_per_day = kpis.average(cint(r.visits), cint(r.days))
		r.currency = currency
	columns = [
		col("Rep", "sales_rep", "Link", 170, "SFA Sales Rep"),
		col("Name", "rep_name", "Data", 140),
		col("Territory", "territory", "Link", 120, "Territory"),
		col("Days", "days", "Int", 60),
		col("Visits", "visits", "Int", 70),
		col("Visits / Day", "visits_per_day", "Float", 95),
		col("With Order", "productive", "Int", 90),
		col("Strike Rate %", "strike_rate", "Percent", 105),
		col("Lines / Call", "lines_per_call", "Float", 95),
		col("Order Value", "order_value", "Currency", 120, "currency"),
		col("Average Order", "average_order", "Currency", 115, "currency"),
		col("Collected", "collected", "Currency", 110, "currency"),
		col("Avg Minutes", "avg_minutes", "Float", 95),
		col("Outside Fence", "outside", "Int", 100),
		col("Unplanned", "unplanned", "Int", 85),
		{"fieldname": "currency", "fieldtype": "Link", "options": "Currency", "hidden": 1},
	]
	chart = {
		"data": {
			"labels": [r.rep_name for r in rows],
			"datasets": [{"name": _("Strike Rate %"), "values": [r.strike_rate or 0 for r in rows]}],
		},
		"type": "bar",
		"colors": ["#c2410c"],
	}
	return columns, rows, None, chart if rows else None
