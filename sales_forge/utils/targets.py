"""Targets, incentives and travel claims."""

import frappe
from frappe import _
from frappe.utils import add_months, cint, flt, getdate, now_datetime

from sales_forge.utils import kpis
from sales_forge.utils.erpnext import item_group_sales, revenue
from sales_forge.utils.settings import setting_float, setting_int


def month_bounds(day) -> tuple:
	start = getdate(day).replace(day=1)
	end = frappe.utils.add_days(add_months(start, 1), -1)
	return start, getdate(end)


def compute_target(doc) -> None:
	start, end = month_bounds(doc.month)
	rep = frappe.db.get_value("SFA Sales Rep", doc.sales_rep, ["name", "sales_person"], as_dict=True)
	doc.revenue_achieved = revenue(rep.name, rep.sales_person, start, end)
	visits = frappe.db.sql(
		"""select count(*), sum(outcome = 'Order'), sum(order_lines) from `tabSFA Visit`
		where sales_rep = %s and status = 'Completed' and visit_date between %s and %s""",
		(rep.name, start, end),
	)[0]
	doc.visits_achieved = cint(visits[0])
	doc.productive_visits = cint(visits[1])
	doc.lines_sold = cint(visits[2])
	doc.strike_rate = kpis.strike_rate(doc.productive_visits, doc.visits_achieved) or 0
	doc.new_outlets_achieved = frappe.db.count(
		"SFA Outlet", {"onboarded_by": rep.name, "activated_on": ["between", [start, end]]}
	)
	doc.collection_achieved = flt(
		frappe.db.sql(
			"""select sum(amount) from `tabSFA Collection` where sales_rep = %s and docstatus = 1
			and collection_date between %s and %s""",
			(rep.name, start, end),
		)[0][0]
	)
	groups = item_group_sales(rep.name, rep.sales_person, start, end)
	for row in doc.item_groups:
		row.achieved_qty, row.achieved_amount = groups.get(row.item_group, (0, 0))
	doc.overall_achievement = kpis.weighted_achievement(achievements(doc), weights(doc.incentive_plan))
	doc.last_computed = now_datetime()


def achievements(doc) -> dict:
	return {
		"revenue": kpis.achievement(flt(doc.revenue_achieved), flt(doc.revenue_target)),
		"visits": kpis.achievement(flt(doc.visits_achieved), flt(doc.visits_target)),
		"new_outlets": kpis.achievement(flt(doc.new_outlets_achieved), flt(doc.new_outlets_target)),
		"collection": kpis.achievement(flt(doc.collection_achieved), flt(doc.collection_target)),
	}


def weights(plan: str | None) -> dict:
	if plan:
		w = frappe.db.get_value(
			"SFA Incentive Plan",
			plan,
			["weight_revenue", "weight_visits", "weight_new_outlets", "weight_collection"],
			as_dict=True,
		)
		if w:
			return {
				"revenue": flt(w.weight_revenue),
				"visits": flt(w.weight_visits),
				"new_outlets": flt(w.weight_new_outlets),
				"collection": flt(w.weight_collection),
			}
	return {"revenue": 60, "visits": 20, "new_outlets": 10, "collection": 10}


def recompute_month(day) -> int:
	start, _end = month_bounds(day)
	count = 0
	for name in frappe.get_all("SFA Target", filters={"month": start}, pluck="name"):
		doc = frappe.get_doc("SFA Target", name)
		doc.flags.ignore_permissions = True
		doc.save()
		count += 1
	return count


def make_statement(target_name: str) -> str:
	target = frappe.get_doc("SFA Target", target_name)
	if not target.incentive_plan:
		frappe.throw(_("Give the target an incentive plan first."))
	target.save()
	plan = frappe.get_doc("SFA Incentive Plan", target.incentive_plan)
	a = achievements(target)
	gate_ok = not flt(plan.min_strike_rate) or flt(target.strike_rate) >= flt(plan.min_strike_rate)
	result = kpis.incentive(
		flt(plan.base_amount),
		flt(target.overall_achievement),
		[{"min_achievement": s.min_achievement, "payout_pct": s.payout_pct} for s in plan.slabs],
		flt(plan.accelerator),
		gate_ok,
		flt(plan.cap_pct),
	)
	name = frappe.db.get_value("SFA Incentive Statement", {"target": target.name})
	doc = (
		frappe.get_doc("SFA Incentive Statement", name) if name else frappe.new_doc("SFA Incentive Statement")
	)
	if doc.status in ("Approved", "Paid"):
		frappe.throw(_("Statement {0} is already {1}.").format(doc.name, _(doc.status)))
	doc.update(
		{
			"sales_rep": target.sales_rep,
			"month": target.month,
			"target": target.name,
			"incentive_plan": plan.name,
			"currency": plan.currency,
			"revenue_pct": a["revenue"] or 0,
			"visits_pct": a["visits"] or 0,
			"new_outlets_pct": a["new_outlets"] or 0,
			"collection_pct": a["collection"] or 0,
			"weighted_pct": target.overall_achievement,
			"strike_rate": target.strike_rate,
			"base_amount": plan.base_amount,
			"payout_pct": result["payout_pct"],
			"amount": result["amount"],
			"gated": 1 if result["gated"] else 0,
		}
	)
	doc.flags.ignore_permissions = True
	doc.save()
	return doc.name


# ----------------------------------------------------------------------------- travel claims


def fill_claim(doc) -> None:
	start, end = month_bounds(doc.month)
	rate = flt(frappe.db.get_value("SFA Sales Rep", doc.sales_rep, "mileage_rate")) or setting_float(
		"mileage_rate", 0
	)
	allowance = setting_float("daily_allowance", 0)
	min_visits = setting_int("min_visits_for_allowance", 1)
	keep_other = {r.day_log: (r.other_expenses, r.note) for r in doc.days}
	doc.set("days", [])
	for log in frappe.get_all(
		"SFA Day Log",
		filters={"sales_rep": doc.sales_rep, "log_date": ["between", [start, end]], "status": "Closed"},
		fields=["name", "log_date", "visits", "claim_km", "travel_claim"],
		order_by="log_date",
	):
		if log.travel_claim and log.travel_claim != doc.name:
			continue
		other, note = keep_other.get(log.name, (0, None))
		doc.append(
			"days",
			{
				"day_log": log.name,
				"log_date": log.log_date,
				"visits": log.visits,
				"claim_km": log.claim_km,
				"mileage": round(flt(log.claim_km) * rate, 2),
				"allowance": allowance if cint(log.visits) >= min_visits else 0,
				"other_expenses": other,
				"note": note,
			},
		)
	doc.rate = rate


def total_claim(doc) -> None:
	doc.total_km = round(sum(flt(r.claim_km) for r in doc.days), 1)
	doc.total_amount = round(
		sum(flt(r.mileage) + flt(r.allowance) + flt(r.other_expenses) for r in doc.days), 2
	)


def link_days(doc, cancel: bool = False) -> None:
	for row in doc.days:
		if row.day_log:
			frappe.db.set_value(
				"SFA Day Log",
				row.day_log,
				"travel_claim",
				None if cancel else doc.name,
				update_modified=False,
			)
