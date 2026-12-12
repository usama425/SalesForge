"""Whitelisted endpoints: the field app, the field map, the leaderboard and the settings buttons."""

import json

import frappe
from frappe import _
from frappe.utils import cint, flt, getdate

from sales_forge.utils import field, geo, planning
from sales_forge.utils.roles import require_manager, require_staff, require_supervisor
from sales_forge.utils.settings import today


def as_list(value):
	if isinstance(value, str):
		value = json.loads(value or "[]")
	return value or []


# ----------------------------------------------------------------------------- field app


@frappe.whitelist()
def field_today():
	return field.today_data(field.get_rep())


@frappe.whitelist(methods=["POST"])
def start_day(lat=None, lng=None, odometer=None):
	field.start_day(field.get_rep(), lat, lng, odometer)
	return field_today()


@frappe.whitelist(methods=["POST"])
def end_day(lat=None, lng=None, odometer=None):
	log = field.end_day(field.get_rep(), lat, lng, odometer)
	return {
		"visits": log.visits,
		"productive": log.productive_visits,
		"orders": log.order_value,
		"km": log.claim_km,
	}


@frappe.whitelist(methods=["POST"])
def check_in(outlet: str, lat=None, lng=None):
	visit = field.check_in(field.get_rep(), outlet, lat, lng)
	return {
		"visit": visit.name,
		"within_geofence": visit.within_geofence,
		"distance": visit.distance_from_outlet,
	}


@frappe.whitelist()
def catalog(outlet: str, search: str | None = None):
	return field.catalog(field.get_rep(), outlet, search)


@frappe.whitelist(methods=["POST"])
def preview_order(visit: str, lines=None):
	from sales_forge.utils import scheme_ops
	from sales_forge.utils.erpnext import item_prices, price_list_for

	doc = field.own_visit(visit)
	outlet = frappe.get_doc("SFA Outlet", doc.outlet)
	lines = as_list(lines)
	prices = item_prices([line["item_code"] for line in lines], price_list_for(outlet.customer))
	return scheme_ops.price(lines, outlet, doc.visit_date, prices)


@frappe.whitelist(methods=["POST"])
def place_order(visit: str, lines=None):
	order = field.place_order(field.own_visit(visit), as_list(lines))
	return {
		"doctype": order.doctype,
		"name": order.name,
		"total": order.grand_total,
		"status": order.docstatus,
	}


@frappe.whitelist(methods=["POST"])
def collect(visit: str, amount, mode: str = "Cash", reference_no: str | None = None):
	doc = field.collect(field.own_visit(visit), flt(amount), mode, reference_no)
	return {"name": doc.name, "payment_entry": doc.payment_entry, "allocation": doc.allocation}


@frappe.whitelist(methods=["POST"])
def check_out(
	visit: str,
	outcome: str | None = None,
	reason: str | None = None,
	notes: str | None = None,
	lat=None,
	lng=None,
):
	doc = field.check_out(field.own_visit(visit), outcome, reason, notes, lat, lng)
	return {"name": doc.name, "duration": doc.duration_minutes}


@frappe.whitelist(methods=["POST"])
def skip_stop(plan: str, row: str, reason: str):
	rep = field.get_rep()
	doc = frappe.get_doc("SFA Journey Plan", plan)
	if doc.sales_rep != rep.name:
		frappe.throw(_("This is not your plan."), frappe.PermissionError)
	doc.skip(row, reason)


@frappe.whitelist()
def nearby_outlets(lat=None, lng=None, search: str | None = None):
	"""Outlets to visit off the plan: the closest ones to the rep, or a name search."""
	field.get_rep()
	filters = {"status": ["!=", "Inactive"]}
	or_filters = {"outlet_name": ["like", f"%{search}%"], "name": ["like", f"%{search}%"]} if search else None
	rows = frappe.get_all(
		"SFA Outlet",
		filters=filters,
		or_filters=or_filters,
		fields=["name", "outlet_name", "latitude", "longitude", "channel", "status"],
		limit=300,
	)
	here = field.gps(lat, lng)
	for r in rows:
		p = planning.point(r)
		r.km = round(geo.haversine(here, p), 2) if here and p else None
	rows.sort(key=lambda r: (r.km is None, r.km or 0, r.outlet_name))
	return rows[:20]


@frappe.whitelist(methods=["POST"])
def add_outlet(
	outlet_name: str,
	channel: str = "Retail",
	owner_name: str | None = None,
	phone: str | None = None,
	lat=None,
	lng=None,
):
	rep = field.get_rep()
	p = field.gps(lat, lng)
	doc = frappe.get_doc(
		{
			"doctype": "SFA Outlet",
			"outlet_name": outlet_name.strip(),
			"channel": channel,
			"owner_name": owner_name,
			"phone": phone,
			"territory": rep.territory,
			"latitude": p[0] if p else None,
			"longitude": p[1] if p else None,
			"location_verified": 1 if p else 0,
			"status": "Prospect",
			"onboarded_by": rep.name,
		}
	)
	doc.insert()
	return doc.name


# ----------------------------------------------------------------------------- supervisors


@frappe.whitelist()
def map_data(day: str | None = None, rep: str | None = None):
	from sales_forge.utils.beats import days_since

	require_staff()
	day = getdate(day or today())
	outlet_filters = {"status": ["!=", "Inactive"], "latitude": ["!=", 0]}
	outlets = frappe.get_all(
		"SFA Outlet",
		filters=outlet_filters,
		fields=[
			"name",
			"outlet_name",
			"latitude",
			"longitude",
			"last_visit_date",
			"status",
			"beat",
			"outlet_class",
		],
		limit=3000,
	)
	for o in outlets:
		o.days = days_since(getdate(o.last_visit_date) if o.last_visit_date else None, day)
	visit_filters = {"visit_date": day}
	if rep:
		visit_filters["sales_rep"] = rep
	visits = frappe.get_all(
		"SFA Visit",
		filters=visit_filters,
		fields=[
			"name",
			"sales_rep",
			"outlet_name",
			"check_in_time",
			"check_in_latitude",
			"check_in_longitude",
			"outcome",
			"order_value",
			"within_geofence",
			"status",
		],
		order_by="check_in_time asc",
	)
	reps = {r.name: r.rep_name for r in frappe.get_all("SFA Sales Rep", fields=["name", "rep_name"])}
	for v in visits:
		v.rep_name = reps.get(v.sales_rep, v.sales_rep)
		v.check_in_time = str(v.check_in_time or "")
	return {"outlets": [o for o in outlets if planning.point(o)], "visits": visits, "reps": reps}


@frappe.whitelist()
def leaderboard(month: str | None = None):
	from sales_forge.utils import kpis
	from sales_forge.utils.targets import month_bounds

	require_staff()
	start, end = month_bounds(month or today())
	rows = []
	targets = {t.sales_rep: t for t in frappe.get_all("SFA Target", filters={"month": start}, fields=["*"])}
	for rep in frappe.get_all(
		"SFA Sales Rep", filters={"is_active": 1}, fields=["name", "rep_name", "territory"]
	):
		v = frappe.db.sql(
			"""select count(*), sum(outcome = 'Order'), sum(order_lines), sum(order_value), sum(collected_amount)
			from `tabSFA Visit` where sales_rep = %s and status = 'Completed' and visit_date between %s and %s""",
			(rep.name, start, end),
		)[0]
		t = targets.get(rep.name) or frappe._dict()
		rows.append(
			{
				"rep": rep.name,
				"rep_name": rep.rep_name,
				"territory": rep.territory,
				"visits": cint(v[0]),
				"productive": cint(v[1]),
				"strike_rate": kpis.strike_rate(cint(v[1]), cint(v[0])),
				"lines_per_call": kpis.lines_per_call(cint(v[2]), cint(v[1])),
				"field_orders": flt(v[3]),
				"collections": flt(v[4]),
				"achievement": t.overall_achievement,
				"revenue": t.revenue_achieved,
				"revenue_target": t.revenue_target,
			}
		)
	rows.sort(key=lambda r: (-(r["achievement"] or 0), -r["field_orders"]))
	currency = frappe.db.get_single_value("SalesForge Settings", "currency")
	return {"month": str(start), "rows": rows, "currency": currency}


@frappe.whitelist(methods=["POST"])
def make_journey_plans(start: str | None = None, days=7):
	require_supervisor()
	return planning.make_plans(start, cint(days) or 7)


@frappe.whitelist(methods=["POST"])
def run_daily():
	from sales_forge.tasks import daily

	require_manager()
	daily()


@frappe.whitelist(methods=["POST"])
def load_demo():
	from sales_forge.utils.demo import load

	require_manager()
	return load()
