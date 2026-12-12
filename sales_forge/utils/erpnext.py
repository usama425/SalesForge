"""ERPNext side of SalesForge: custom fields, customers from outlets, field orders as Sales Orders or
van-sales Sales Invoices, collections as Payment Entries, and the sales figures targets are measured on."""

import frappe
from frappe import _
from frappe.utils import add_days, cint, flt, getdate

from sales_forge.utils.kpis import allocate
from sales_forge.utils.settings import get_company, setting, setting_int

# ERPNext records our roles must read to take orders and collect payments in their own name
READ_ACCESS = [
	"Item",
	"Item Group",
	"Item Price",
	"Price List",
	"UOM",
	"Warehouse",
	"Customer",
	"Customer Group",
	"Territory",
	"Sales Person",
	"Company",
	"Currency",
	"Account",
	"Mode of Payment",
	"Sales Taxes and Charges Template",
	"Sales Order",
	"Sales Invoice",
	"Payment Entry",
]


def get_custom_fields() -> dict:
	rep = {
		"fieldname": "sfa_sales_rep",
		"label": "Field Sales Rep",
		"fieldtype": "Link",
		"options": "SFA Sales Rep",
		"insert_after": "customer_name",
		"read_only": 1,
		"no_copy": 1,
		"in_standard_filter": 1,
	}
	visit = {
		"fieldname": "sfa_visit",
		"label": "Field Visit",
		"fieldtype": "Link",
		"options": "SFA Visit",
		"insert_after": "sfa_sales_rep",
		"read_only": 1,
		"no_copy": 1,
	}
	schemes = {
		"fieldname": "sfa_schemes",
		"label": "Schemes Applied",
		"fieldtype": "Small Text",
		"insert_after": "sfa_visit",
		"read_only": 1,
		"no_copy": 1,
		"print_hide": 1,
	}
	return {
		"Sales Order": [rep, visit, schemes],
		"Sales Invoice": [rep, visit, schemes],
		"Payment Entry": [
			{
				"fieldname": "sfa_collection",
				"label": "Field Collection",
				"fieldtype": "Link",
				"options": "SFA Collection",
				"insert_after": "party_name",
				"read_only": 1,
				"no_copy": 1,
			}
		],
		"Customer": [
			{
				"fieldname": "sfa_outlet",
				"label": "Field Outlet",
				"fieldtype": "Link",
				"options": "SFA Outlet",
				"insert_after": "customer_group",
				"read_only": 1,
				"no_copy": 1,
			}
		],
	}


def sync_custom_fields():
	from frappe.custom.doctype.custom_field.custom_field import create_custom_fields

	create_custom_fields(get_custom_fields(), ignore_validate=True, update=True)


def grant_read_access(roles) -> None:
	from frappe.permissions import add_permission

	for doctype in READ_ACCESS:
		if not frappe.db.exists("DocType", doctype):
			continue
		for role in roles:
			if not frappe.db.exists(
				"Custom DocPerm", {"parent": doctype, "role": role}
			) and not frappe.db.exists("DocPerm", {"parent": doctype, "role": role}):
				add_permission(doctype, role, 0)


# ----------------------------------------------------------------------------- customers


def make_customer(outlet) -> str:
	if outlet.customer:
		return outlet.customer
	customer = frappe.get_doc(
		{
			"doctype": "Customer",
			"customer_name": outlet.outlet_name,
			"customer_type": "Company",
			"customer_group": setting("customer_group")
			or frappe.db.get_value("Customer Group", {"is_group": 0})
			or "All Customer Groups",
			"territory": outlet.territory
			or setting("territory")
			or frappe.db.get_value("Territory", {"is_group": 0})
			or "All Territories",
			"sfa_outlet": outlet.name,
		}
	)
	customer.flags.ignore_permissions = True
	customer.insert()
	return customer.name


# ----------------------------------------------------------------------------- prices and stock


def price_list_for(customer: str | None) -> str | None:
	own = frappe.db.get_value("Customer", customer, "default_price_list") if customer else None
	return (
		own
		or setting("selling_price_list")
		or frappe.db.get_single_value("Selling Settings", "selling_price_list")
	)


def warehouse_for(rep) -> str | None:
	if rep and rep.get("van_sales") and rep.get("van_warehouse"):
		return rep.van_warehouse
	return setting("default_warehouse") or frappe.db.get_single_value("Stock Settings", "default_warehouse")


def item_prices(items: list[str], price_list: str | None) -> dict:
	if not items or not price_list:
		return {}
	return dict(
		frappe.get_all(
			"Item Price",
			filters={"item_code": ["in", items], "price_list": price_list, "selling": 1},
			fields=["item_code", "price_list_rate"],
			as_list=True,
		)
	)


def stock(items: list[str], warehouse: str | None) -> dict:
	if not items or not warehouse:
		return {}
	return dict(
		frappe.get_all(
			"Bin",
			filters={"item_code": ["in", items], "warehouse": warehouse},
			fields=["item_code", "actual_qty"],
			as_list=True,
		)
	)


# ----------------------------------------------------------------------------- orders


def make_order(visit, rep, outlet, priced: dict) -> object:
	"""A Sales Order (or, for van sales, a stock-updating Sales Invoice) with the scheme prices."""
	van = bool(rep.van_sales and rep.van_warehouse)
	doctype = "Sales Invoice" if van else "Sales Order"
	day = getdate(visit.visit_date)
	warehouse = warehouse_for(rep)
	doc = frappe.new_doc(doctype)
	doc.update(
		{
			"customer": outlet.customer,
			"company": get_company(),
			"selling_price_list": price_list_for(outlet.customer),
			"set_warehouse": warehouse,
			"sfa_sales_rep": rep.name,
			"sfa_visit": visit.name,
		}
	)
	if van:
		doc.update({"posting_date": day, "set_posting_time": 1, "due_date": day, "update_stock": 1})
	else:
		doc.update(
			{"transaction_date": day, "delivery_date": add_days(day, cint(setting("delivery_days") or 2))}
		)
	rows = []
	for line in priced["lines"]:
		rows.append(
			doc.append("items", {"item_code": line["item_code"], "qty": line["qty"], "warehouse": warehouse})
		)
	free_rows = []
	for free in priced["free"]:
		free_rows.append(
			doc.append("items", {"item_code": free["item_code"], "qty": free["qty"], "warehouse": warehouse})
		)
	if not van:
		for row in doc.items:
			row.delivery_date = doc.delivery_date
	if rep.sales_person:
		doc.append("sales_team", {"sales_person": rep.sales_person, "allocated_percentage": 100})
	from erpnext.controllers.accounts_controller import get_default_taxes_and_charges

	taxes = get_default_taxes_and_charges("Sales Taxes and Charges Template", company=doc.company)
	if taxes and taxes.get("taxes"):
		doc.taxes_and_charges = taxes.get("taxes_and_charges")
		for tax in taxes["taxes"]:
			doc.append("taxes", tax)
	doc.run_method("set_missing_values")
	# put our scheme prices back over anything item details or pricing rules filled in
	for row, line in zip(rows, priced["lines"], strict=True):
		row.price_list_rate = line["rate"]
		row.discount_percentage = line["discount_pct"]
		row.rate = round(line["rate"] * (1 - line["discount_pct"] / 100), 6)
		row.ignore_pricing_rule = 1 if row.meta.has_field("ignore_pricing_rule") else 0
	for row in free_rows:
		row.price_list_rate = row.price_list_rate or 0
		row.discount_percentage = 100
		row.rate = 0
		row.is_free_item = 1
	doc.ignore_pricing_rule = 1
	notes = sorted({x["scheme"] for x in priced["lines"] + priced["free"] if x.get("scheme")})
	if priced.get("order_scheme"):
		notes.append(f"{priced['order_scheme']} ({priced['order_discount_pct']}% on the order)")
	doc.sfa_schemes = ", ".join(notes) or None
	doc.run_method("calculate_taxes_and_totals")
	doc.flags.ignore_permissions = True
	doc.insert()
	if setting_int("submit_orders"):
		doc.submit()
	return doc


# ----------------------------------------------------------------------------- collections


def outstanding_invoices(customer: str) -> list[dict]:
	return frappe.get_all(
		"Sales Invoice",
		filters={
			"customer": customer,
			"docstatus": 1,
			"outstanding_amount": [">", 0],
			"company": get_company(),
		},
		fields=["name", "due_date", "outstanding_amount as outstanding"],
		order_by="due_date asc, name asc",
	)


def make_payment_entry(collection) -> object:
	"""A Receive Payment Entry from the customer, allocated to their oldest invoices first; whatever is
	left stays unallocated as an advance."""
	from erpnext.accounts.party import get_party_account

	company = get_company()
	account = (
		setting("cash_account")
		if collection.mode == "Cash"
		else setting("bank_account") or setting("cash_account")
	)
	if not account:
		frappe.throw(_("Set the cash and bank accounts for collections in SalesForge Settings."))
	allocations, _left = allocate(outstanding_invoices(collection.customer), flt(collection.amount))
	pe = frappe.new_doc("Payment Entry")
	pe.update(
		{
			"payment_type": "Receive",
			"company": company,
			"posting_date": collection.collection_date,
			"party_type": "Customer",
			"party": collection.customer,
			"paid_from": get_party_account("Customer", collection.customer, company),
			"paid_to": account,
			"paid_amount": flt(collection.amount),
			"received_amount": flt(collection.amount),
			"source_exchange_rate": 1,
			"target_exchange_rate": 1,
			"reference_no": collection.reference_no or collection.name,
			"reference_date": collection.reference_date or collection.collection_date,
			"remarks": _("Collected by {0} at {1} ({2})").format(
				collection.sales_rep, collection.outlet, collection.name
			),
			"sfa_collection": collection.name,
		}
	)
	for a in allocations:
		pe.append(
			"references",
			{
				"reference_doctype": "Sales Invoice",
				"reference_name": a["name"],
				"allocated_amount": a["allocated"],
			},
		)
	pe.run_method("set_missing_values")
	if pe.meta.has_field("references") and hasattr(pe, "set_missing_ref_details"):
		pe.set_missing_ref_details()
	pe.flags.ignore_permissions = True
	pe.insert()
	if setting_int("submit_payments"):
		pe.submit()
	collection.db_set(
		{
			"payment_entry": pe.name,
			"allocation": "\n".join(f"{a['name']}: {a['allocated']}" for a in allocations) or _("On account"),
		}
	)
	return pe


def cancel_payment_entry(collection) -> None:
	name = collection.payment_entry
	if not name or not frappe.db.exists("Payment Entry", name):
		return
	if frappe.db.get_value("Payment Entry", name, "docstatus") == 0:
		collection.db_set("payment_entry", None)
		frappe.delete_doc("Payment Entry", name, ignore_permissions=True)
	else:
		frappe.throw(_("Payment Entry {0} is posted; cancel it first.").format(name))


# ----------------------------------------------------------------------------- achievement


def revenue(rep: str, sales_person: str | None, start, end) -> float:
	"""Net sales of a rep in a period: invoices (or orders) they made in the field or that name their
	sales person in the sales team."""
	invoices = setting_int("count_invoices", 1)
	doctype, date_field = (
		("Sales Invoice", "posting_date") if invoices else ("Sales Order", "transaction_date")
	)
	return flt(
		frappe.db.sql(
			f"""select sum(d.base_net_total) from `tab{doctype}` d
			where d.docstatus = 1 and d.{date_field} between %(start)s and %(end)s and d.company = %(company)s
			and (d.sfa_sales_rep = %(rep)s or exists (select 1 from `tabSales Team` t where t.parent = d.name
				and t.parenttype = %(doctype)s and t.sales_person = %(person)s))""",
			{
				"start": start,
				"end": end,
				"rep": rep,
				"person": sales_person or "",
				"doctype": doctype,
				"company": get_company(),
			},
		)[0][0]
	)


def item_group_sales(rep: str, sales_person: str | None, start, end) -> dict:
	invoices = setting_int("count_invoices", 1)
	doctype, child, date_field = (
		("Sales Invoice", "Sales Invoice Item", "posting_date")
		if invoices
		else ("Sales Order", "Sales Order Item", "transaction_date")
	)
	rows = frappe.db.sql(
		f"""select i.item_group, sum(i.stock_qty), sum(i.base_net_amount) from `tab{child}` i
		join `tab{doctype}` d on d.name = i.parent
		where d.docstatus = 1 and d.{date_field} between %(start)s and %(end)s
		and (d.sfa_sales_rep = %(rep)s or exists (select 1 from `tabSales Team` t where t.parent = d.name
			and t.parenttype = %(doctype)s and t.sales_person = %(person)s))
		group by i.item_group""",
		{"start": start, "end": end, "rep": rep, "person": sales_person or "", "doctype": doctype},
	)
	return {g: (flt(q), flt(a)) for g, q, a in rows}
