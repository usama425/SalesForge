# Copyright (c) 2026, Usama Abdullah and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.utils import flt

from sales_forge.utils import kpis
from sales_forge.utils.reports import col
from sales_forge.utils.targets import month_bounds


def execute(filters=None):
	filters = frappe._dict(filters or {})
	start, _end = month_bounds(filters.get("month"))
	query = {"month": start}
	if filters.get("sales_rep"):
		query["sales_rep"] = filters.sales_rep
	rows = frappe.get_all(
		"SFA Target",
		filters=query,
		fields=[
			"name",
			"sales_rep",
			"revenue_target",
			"revenue_achieved",
			"visits_target",
			"visits_achieved",
			"new_outlets_target",
			"new_outlets_achieved",
			"collection_target",
			"collection_achieved",
			"strike_rate",
			"overall_achievement",
			"currency",
		],
		order_by="overall_achievement desc",
	)
	for r in rows:
		r.revenue_pct = kpis.achievement(flt(r.revenue_achieved), flt(r.revenue_target))
		r.visits_pct = kpis.achievement(flt(r.visits_achieved), flt(r.visits_target))
		r.outlets_pct = kpis.achievement(flt(r.new_outlets_achieved), flt(r.new_outlets_target))
		r.collection_pct = kpis.achievement(flt(r.collection_achieved), flt(r.collection_target))
	columns = [
		col("Target", "name", "Link", 120, "SFA Target"),
		col("Rep", "sales_rep", "Link", 170, "SFA Sales Rep"),
		col("Revenue Target", "revenue_target", "Currency", 120, "currency"),
		col("Revenue", "revenue_achieved", "Currency", 120, "currency"),
		col("Revenue %", "revenue_pct", "Percent", 90),
		col("Visits Target", "visits_target", "Int", 100),
		col("Visits", "visits_achieved", "Int", 70),
		col("Visits %", "visits_pct", "Percent", 80),
		col("New Outlets %", "outlets_pct", "Percent", 105),
		col("Collections %", "collection_pct", "Percent", 105),
		col("Strike Rate %", "strike_rate", "Percent", 100),
		col("Weighted %", "overall_achievement", "Percent", 95),
		{"fieldname": "currency", "fieldtype": "Link", "options": "Currency", "hidden": 1},
	]
	chart = {
		"data": {
			"labels": [r.sales_rep for r in rows],
			"datasets": [{"name": _("Weighted %"), "values": [flt(r.overall_achievement) for r in rows]}],
			"yMarkers": [{"label": "100%", "value": 100}],
		},
		"type": "bar",
		"colors": ["#c2410c"],
	}
	return columns, rows, None, chart if rows else None
