# Copyright (c) 2026, Usama Abdullah and contributors
# For license information, please see license.txt

import frappe
from frappe.utils import flt

from sales_forge.utils.reports import col
from sales_forge.utils.settings import today


def execute(filters=None):
	filters = frappe._dict(filters or {})
	query = {}
	if filters.get("active_only"):
		query.update(is_active=1, valid_to=[">=", today()])
	rows = frappe.get_all(
		"SFA Scheme",
		filters=query,
		fields=[
			"name",
			"scheme_type",
			"valid_from",
			"valid_to",
			"is_active",
			"times_used",
			"value_given",
			"budget",
			"currency",
		],
		order_by="value_given desc",
	)
	for r in rows:
		r.budget_used = round(100 * flt(r.value_given) / flt(r.budget), 1) if flt(r.budget) else None
		r.orders = frappe.db.count(
			"Sales Order", {"docstatus": ["<", 2], "sfa_schemes": ["like", f"%{r.name}%"]}
		) + frappe.db.count("Sales Invoice", {"docstatus": ["<", 2], "sfa_schemes": ["like", f"%{r.name}%"]})
	columns = [
		col("Scheme", "name", "Link", 180, "SFA Scheme"),
		col("Type", "scheme_type", "Data", 110),
		col("From", "valid_from", "Date", 95),
		col("To", "valid_to", "Date", 95),
		col("Active", "is_active", "Check", 65),
		col("Orders", "orders", "Int", 75),
		col("Times Used", "times_used", "Int", 90),
		col("Value Given", "value_given", "Currency", 120, "currency"),
		col("Budget", "budget", "Currency", 110, "currency"),
		col("Budget Used %", "budget_used", "Percent", 110),
		{"fieldname": "currency", "fieldtype": "Link", "options": "Currency", "hidden": 1},
	]
	return columns, rows
