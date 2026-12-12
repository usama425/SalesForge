"""Trade schemes with no Frappe imports.

Line schemes (the best one wins for each line):
- Free Item: buy `min_qty`, get `free_qty` of `free_item` (repeats for each multiple).
- Quantity Slab: the highest slab the line quantity reaches gives its discount percent.
Order scheme (applied after the line schemes, best slab only):
- Value Slab: the order value after line discounts gives a discount percent on every line. It looks at
  the whole order, so only its channel and outlet class limits apply.
"""

LINE_TYPES = ("Free Item", "Quantity Slab")


def applies(scheme: dict, line: dict, outlet: dict) -> bool:
	items = scheme.get("items") or []
	groups = scheme.get("item_groups") or []
	if items and line.get("item_code") not in items:
		return False
	if groups and line.get("item_group") not in groups:
		return False
	channels = scheme.get("channels") or []
	if channels and outlet.get("channel") not in channels:
		return False
	classes = scheme.get("classes") or []
	if classes and outlet.get("outlet_class") not in classes:
		return False
	return True


def best_slab(slabs: list[dict], value: float, key: str) -> dict | None:
	reached = [s for s in slabs if value >= float(s.get(key) or 0) and float(s.get(key) or 0) > 0]
	return max(reached, key=lambda s: float(s.get(key) or 0)) if reached else None


def line_benefit(scheme: dict, line: dict, free_item_rates: dict) -> dict | None:
	qty, rate = float(line["qty"]), float(line["rate"])
	if scheme["scheme_type"] == "Free Item":
		slab = best_slab(scheme["slabs"], qty, "min_qty")
		if not slab or not slab.get("free_item"):
			return None
		multiples = int(qty // float(slab["min_qty"]))
		free_qty = multiples * float(slab.get("free_qty") or 0)
		if free_qty <= 0:
			return None
		value = free_qty * float(
			free_item_rates.get(slab["free_item"], rate if slab["free_item"] == line["item_code"] else 0)
		)
		return {
			"scheme": scheme["name"],
			"discount_pct": 0.0,
			"free_item": slab["free_item"],
			"free_qty": free_qty,
			"value": round(value, 2),
		}
	if scheme["scheme_type"] == "Quantity Slab":
		slab = best_slab(scheme["slabs"], qty, "min_qty")
		if not slab:
			return None
		pct = float(slab.get("discount_pct") or 0)
		return {
			"scheme": scheme["name"],
			"discount_pct": pct,
			"free_item": None,
			"free_qty": 0,
			"value": round(qty * rate * pct / 100, 2),
		}
	return None


def apply(lines: list[dict], schemes: list[dict], outlet: dict, free_item_rates: dict | None = None) -> dict:
	"""lines: [{"item_code", "item_group", "qty", "rate"}] → priced lines, free lines and totals."""
	free_item_rates = free_item_rates or {}
	out, free = [], []
	for line in lines:
		candidates = [
			b
			for s in schemes
			if s["scheme_type"] in LINE_TYPES and applies(s, line, outlet)
			for b in [line_benefit(s, line, free_item_rates)]
			if b
		]
		best = max(candidates, key=lambda b: b["value"], default=None)
		row = dict(
			line, discount_pct=best["discount_pct"] if best else 0.0, scheme=best["scheme"] if best else None
		)
		row["amount"] = round(float(line["qty"]) * float(line["rate"]) * (1 - row["discount_pct"] / 100), 2)
		out.append(row)
		if best and best["free_item"]:
			free.append(
				{
					"item_code": best["free_item"],
					"qty": best["free_qty"],
					"rate": 0.0,
					"amount": 0.0,
					"scheme": best["scheme"],
					"for_item": line["item_code"],
				}
			)
	subtotal = round(sum(r["amount"] for r in out), 2)
	order_scheme, order_pct = None, 0.0
	for s in schemes:
		if s["scheme_type"] != "Value Slab":
			continue
		if (s.get("channels") and outlet.get("channel") not in s["channels"]) or (
			s.get("classes") and outlet.get("outlet_class") not in s["classes"]
		):
			continue
		slab = best_slab(s["slabs"], subtotal, "min_amount")
		if slab and float(slab.get("discount_pct") or 0) > order_pct:
			order_scheme, order_pct = s["name"], float(slab["discount_pct"])
	if order_pct:
		for r in out:
			# discounts compound: the order discount applies to the price after the line discount
			r["discount_pct"] = round(100 - (100 - r["discount_pct"]) * (100 - order_pct) / 100, 4)
			r["amount"] = round(float(r["qty"]) * float(r["rate"]) * (1 - r["discount_pct"] / 100), 2)
	gross = round(sum(float(r["qty"]) * float(r["rate"]) for r in out), 2)
	net = round(sum(r["amount"] for r in out), 2)
	return {
		"lines": out,
		"free": free,
		"gross": gross,
		"net": net,
		"discount": round(gross - net, 2),
		"order_scheme": order_scheme,
		"order_discount_pct": order_pct,
	}
