# Copyright (c) 2026, Usama Abdullah and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.utils import flt

from sales_forge.utils.reports import col, date_range


def execute(filters=None):
	filters = frappe._dict(filters or {})
	start, end = date_range(filters)
	params = {"start": start, "end": end}
	cond = ""
	for k, f in (("sales_rep", "sales_rep"), ("mode", "mode")):
		if filters.get(k):
			cond += f" and c.{f} = %({k})s"
			params[k] = filters[k]
	rows = frappe.db.sql(
		f"""select c.sales_rep, r.rep_name, count(*) as collections, sum(c.amount) as amount,
			sum(case when c.mode = 'Cash' then c.amount else 0 end) as cash,
			sum(case when c.mode != 'Cash' then c.amount else 0 end) as non_cash,
			sum(case when c.mode = 'Cash' and c.status = 'Collected' then c.amount else 0 end) as not_deposited,
			sum(case when c.status = 'Verified' then c.amount else 0 end) as verified,
			sum(c.payment_entry is null) as no_entry
		from `tabSFA Collection` c join `tabSFA Sales Rep` r on r.name = c.sales_rep
		where c.docstatus = 1 and c.collection_date >= %(start)s and c.collection_date < %(end)s{cond}
		group by c.sales_rep, r.rep_name order by amount desc""",
		params,
		as_dict=True,
	)
	currency = frappe.db.get_single_value("SalesForge Settings", "currency")
	for r in rows:
		r.currency = currency
	columns = [
		col("Rep", "sales_rep", "Link", 170, "SFA Sales Rep"),
		col("Name", "rep_name", "Data", 150),
		col("Collections", "collections", "Int", 95),
		col("Amount", "amount", "Currency", 120, "currency"),
		col("Cash", "cash", "Currency", 110, "currency"),
		col("Cheque / Transfer", "non_cash", "Currency", 130, "currency"),
		col("Cash Not Deposited", "not_deposited", "Currency", 140, "currency"),
		col("Verified", "verified", "Currency", 110, "currency"),
		col("Without Payment Entry", "no_entry", "Int", 150),
		{"fieldname": "currency", "fieldtype": "Link", "options": "Currency", "hidden": 1},
	]
	summary = [
		{
			"label": _("Collected"),
			"value": sum(flt(r.amount) for r in rows),
			"datatype": "Currency",
			"indicator": "green",
		},
		{
			"label": _("Cash not deposited"),
			"value": sum(flt(r.not_deposited) for r in rows),
			"datatype": "Currency",
			"indicator": "orange",
		},
	]
	return columns, rows, None, None, summary
