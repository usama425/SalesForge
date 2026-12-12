"""Schemes on the database: the ones that apply today, pricing an order and tracking what was given."""

import frappe
from frappe import _
from frappe.utils import flt, getdate

from sales_forge.utils import schemes as engine


def lines_of(text) -> list[str]:
	return [x.strip() for x in str(text or "").replace(",", "\n").splitlines() if x.strip()]


def active(day) -> list[dict]:
	day = getdate(day)
	out = []
	for s in frappe.get_all(
		"SFA Scheme",
		filters={"is_active": 1, "valid_from": ["<=", day], "valid_to": [">=", day]},
		fields=[
			"name",
			"scheme_type",
			"items",
			"item_groups",
			"channels",
			"outlet_classes",
			"budget",
			"value_given",
		],
	):
		if flt(s.budget) and flt(s.value_given) >= flt(s.budget):
			continue
		slabs = frappe.get_all(
			"SFA Scheme Slab",
			filters={"parent": s.name, "parenttype": "SFA Scheme"},
			fields=["min_qty", "min_amount", "discount_pct", "free_item", "free_qty"],
			order_by="idx",
		)
		out.append(
			{
				"name": s.name,
				"scheme_type": s.scheme_type,
				"items": lines_of(s.items),
				"item_groups": lines_of(s.item_groups),
				"channels": lines_of(s.channels),
				"classes": lines_of(s.outlet_classes),
				"slabs": slabs,
			}
		)
	return out


def price(lines: list[dict], outlet, day, prices: dict) -> dict:
	"""lines: [{"item_code", "qty"}] → engine result, with rates from the price list."""
	codes = [line["item_code"] for line in lines]
	groups = dict(
		frappe.get_all(
			"Item", filters={"name": ["in", codes or [""]]}, fields=["name", "item_group"], as_list=True
		)
	)
	priced_lines = []
	for line in lines:
		qty = flt(line.get("qty"))
		if qty <= 0:
			continue
		if line["item_code"] not in prices:
			frappe.throw(_("{0} has no price in the price list.").format(line["item_code"]))
		priced_lines.append(
			{
				"item_code": line["item_code"],
				"item_group": groups.get(line["item_code"]),
				"qty": qty,
				"rate": flt(prices[line["item_code"]]),
			}
		)
	if not priced_lines:
		frappe.throw(_("Add at least one item."))
	schemes = active(day)
	free_items = {slab.get("free_item") for s in schemes for slab in s["slabs"] if slab.get("free_item")}
	from sales_forge.utils.erpnext import item_prices, price_list_for

	free_rates = item_prices(list(free_items), price_list_for(outlet.customer)) if free_items else {}
	return engine.apply(
		priced_lines, schemes, {"channel": outlet.channel, "outlet_class": outlet.outlet_class}, free_rates
	)


def record_usage(priced: dict, free_rates: dict | None = None) -> None:
	used: dict = {}
	for line in priced["lines"]:
		if line.get("scheme"):
			used[line["scheme"]] = (
				used.get(line["scheme"], 0) + flt(line["qty"]) * flt(line["rate"]) - flt(line["amount"])
			)
	for free in priced["free"]:
		used[free["scheme"]] = used.get(free["scheme"], 0) + flt(free["qty"]) * flt(
			(free_rates or {}).get(free["item_code"])
		)
	if priced.get("order_scheme"):
		used.setdefault(priced["order_scheme"], 0)
	for name, value in used.items():
		frappe.db.sql(
			"""update `tabSFA Scheme` set times_used = ifnull(times_used, 0) + 1,
			value_given = ifnull(value_given, 0) + %s where name = %s""",
			(round(value, 2), name),
		)
