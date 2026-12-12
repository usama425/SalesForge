# Copyright (c) 2026, Usama Abdullah and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.utils import flt

from sales_forge.utils.beats import compliance, visits_per_month
from sales_forge.utils.reports import col
from sales_forge.utils.targets import month_bounds


def execute(filters=None):
	"""Visits each outlet got in a month against what its class needs (weekly, fortnightly or monthly)."""
	filters = frappe._dict(filters or {})
	start, end = month_bounds(filters.get("month"))
	frequency = dict(frappe.get_all("SFA Outlet Class", fields=["name", "visit_frequency"], as_list=True))
	query = {"status": "Active"}
	for k in ("territory", "outlet_class"):
		if filters.get(k):
			query[k] = filters[k]
	outlets = frappe.get_all(
		"SFA Outlet", filters=query, fields=["name", "outlet_name", "outlet_class", "territory", "beat"]
	)
	visits = dict(
		frappe.db.sql(
			"""select outlet, count(*) from `tabSFA Visit` where status = 'Completed' and visit_date between %s and %s group by outlet""",
			(start, end),
		)
	)
	rows = []
	for o in outlets:
		required = round(visits_per_month(frequency.get(o.outlet_class, "Monthly")), 1)
		done = visits.get(o.name, 0)
		pct = compliance(done, required)
		if filters.get("below") and pct is not None and pct >= flt(filters.below):
			continue
		rows.append(dict(o, required=required, visits=done, compliance=pct))
	rows.sort(key=lambda r: (r["compliance"] or 0, r["outlet_name"]))
	columns = [
		col("Outlet", "name", "Link", 110, "SFA Outlet"),
		col("Name", "outlet_name", "Data", 200),
		col("Class", "outlet_class", "Link", 70, "SFA Outlet Class"),
		col("Territory", "territory", "Link", 130, "Territory"),
		col("Beat", "beat", "Link", 140, "SFA Beat"),
		col("Visits Needed", "required", "Float", 110),
		col("Visits", "visits", "Int", 70),
		col("Compliance %", "compliance", "Percent", 110),
	]
	full = sum(1 for r in rows if (r["compliance"] or 0) >= 100)
	summary = [
		{"label": _("Fully covered"), "value": full, "indicator": "green"},
		{"label": _("Below need"), "value": len(rows) - full, "indicator": "red"},
	]
	return columns, rows, None, None, summary
