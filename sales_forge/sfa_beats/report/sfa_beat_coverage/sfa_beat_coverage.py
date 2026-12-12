# Copyright (c) 2026, Usama Abdullah and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.utils import cint

from sales_forge.utils.beats import coverage
from sales_forge.utils.reports import col, date_range

GROUPS = {
	"Rep": ("p.sales_rep", "Rep", "Link", "SFA Sales Rep"),
	"Beat": ("p.beat", "Beat", "Link", "SFA Beat"),
	"Day": ("p.plan_date", "Day", "Date", None),
}


def execute(filters=None):
	filters = frappe._dict(filters or {})
	start, end = date_range(filters)
	expr, label, fieldtype, options = GROUPS[filters.get("group_by") or "Rep"]
	params = {"start": start, "end": end, "rep": filters.get("sales_rep") or ""}
	rep_cond = " and p.sales_rep = %(rep)s" if filters.get("sales_rep") else ""
	rows = frappe.db.sql(
		f"""select {expr} as grp, count(distinct p.name) as plans,
			sum(v.unplanned = 0) as planned, sum(v.unplanned = 0 and v.status = 'Visited') as visited,
			sum(v.status = 'Skipped') as skipped, sum(v.unplanned = 1) as unplanned
		from `tabSFA Journey Plan` p join `tabSFA Journey Plan Visit` v on v.parent = p.name and v.parenttype = 'SFA Journey Plan'
		where p.plan_date >= %(start)s and p.plan_date < %(end)s{rep_cond}
		group by grp order by grp""",
		params,
		as_dict=True,
	)
	for r in rows:
		r.missed = cint(r.planned) - cint(r.visited) - cint(r.skipped)
		r.coverage = coverage(cint(r.planned), cint(r.visited)) or 0
	columns = [
		col(label, "grp", fieldtype, 200, options),
		col("Plans", "plans", "Int", 70),
		col("Planned Visits", "planned", "Int", 110),
		col("Visited", "visited", "Int", 80),
		col("Skipped", "skipped", "Int", 80),
		col("Missed", "missed", "Int", 80),
		col("Unplanned Visits", "unplanned", "Int", 120),
		col("Coverage %", "coverage", "Percent", 100),
	]
	chart = {
		"data": {
			"labels": [str(r.grp) for r in rows[:20]],
			"datasets": [{"name": _("Coverage %"), "values": [r.coverage for r in rows[:20]]}],
		},
		"type": "bar",
		"colors": ["#c2410c"],
	}
	return columns, rows, None, chart if rows else None
