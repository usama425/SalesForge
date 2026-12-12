"""Field sales KPIs and incentives with no Frappe imports."""


def strike_rate(productive: int, visits: int) -> float | None:
	"""Share of visits that ended with an order."""
	return round(100.0 * productive / visits, 1) if visits else None


def lines_per_call(lines: int, productive: int) -> float | None:
	return round(lines / productive, 2) if productive else None


def average(total: float, count: int) -> float | None:
	return round(total / count, 2) if count else None


def achievement(actual: float, target: float) -> float | None:
	return round(100.0 * actual / target, 1) if target else None


def weighted_achievement(kpis: dict, weights: dict, cap: float = 150.0) -> float:
	"""Weighted average of KPI achievements (each capped), over the KPIs that have a target and weight."""
	used = {k: w for k, w in weights.items() if w and kpis.get(k) is not None}
	total_weight = sum(used.values())
	if not total_weight:
		return 0.0
	return round(sum(min(kpis[k], cap) * w for k, w in used.items()) / total_weight, 1)


def payout_pct(achieved: float, slabs: list[dict], accelerator: float = 0.0) -> float:
	"""Payout percent for an achievement: the highest slab reached, plus `accelerator` payout points for
	each achievement point above 100."""
	reached = [s for s in slabs if achieved >= float(s["min_achievement"])]
	pct = max((float(s["payout_pct"]) for s in reached), default=0.0)
	if achieved > 100 and accelerator:
		pct += (achieved - 100) * accelerator
	return round(pct, 2)


def incentive(
	base: float,
	achieved: float,
	slabs: list[dict],
	accelerator: float = 0.0,
	gate_ok: bool = True,
	cap_pct: float = 0.0,
) -> dict:
	"""The incentive for a month: nothing when a gate (e.g. minimum strike rate) is missed, else base x
	payout percent, within the cap."""
	if not gate_ok:
		return {"payout_pct": 0.0, "amount": 0.0, "gated": True}
	pct = payout_pct(achieved, slabs, accelerator)
	if cap_pct:
		pct = min(pct, cap_pct)
	return {"payout_pct": pct, "amount": round(base * pct / 100, 2), "gated": False}


def allocate(invoices: list[dict], amount: float) -> tuple[list[dict], float]:
	"""Spread a collection over outstanding invoices oldest first: [{"name", "due_date", "outstanding"}]
	→ ([{"name", "allocated"}], unallocated)."""
	left = round(amount, 2)
	out = []
	for inv in sorted(invoices, key=lambda i: (i["due_date"], i["name"])):
		if left <= 0:
			break
		take = round(min(left, float(inv["outstanding"])), 2)
		if take > 0:
			out.append({"name": inv["name"], "allocated": take})
			left = round(left - take, 2)
	return out, left


def claim_km(gps_km: float, odometer_km: float | None, tolerance_pct: float = 10.0) -> float:
	"""Kilometres to pay: the odometer reading when it is within tolerance of the GPS track, otherwise the
	GPS distance plus the tolerance (protects against inflated odometer entries)."""
	if not odometer_km:
		return round(gps_km, 1)
	limit = gps_km * (1 + tolerance_pct / 100.0)
	return round(min(odometer_km, limit) if gps_km else odometer_km, 1)


def travel_amount(km: float, rate: float, daily_allowance: float = 0.0, other: float = 0.0) -> float:
	return round(km * rate + daily_allowance + other, 2)
