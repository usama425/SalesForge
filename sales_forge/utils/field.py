"""The field day: start and end with GPS mileage, check-in at an outlet inside its geo-fence, orders with
schemes, collections, check-out, and the data the field app shows."""

import frappe
from frappe import _
from frappe.utils import cint, flt, get_datetime, getdate, now_datetime, time_diff_in_seconds

from sales_forge.utils import geo, kpis, planning
from sales_forge.utils.settings import setting_float, setting_int, today


def get_rep(user: str | None = None, required: bool = True):
	name = planning.rep_for_user(user)
	if not name and required:
		frappe.throw(_("You are not set up as an active field sales rep."), frappe.PermissionError)
	return frappe.get_doc("SFA Sales Rep", name) if name else None


def own_visit(name: str):
	visit = frappe.get_doc("SFA Visit", name)
	rep = get_rep(required=False)
	from sales_forge.utils.roles import is_supervisor

	if not is_supervisor() and (not rep or visit.sales_rep != rep.name):
		frappe.throw(_("This is not your visit."), frappe.PermissionError)
	return visit


def gps(lat, lng):
	p = (flt(lat), flt(lng)) if lat not in (None, "") and lng not in (None, "") else None
	return p if p and geo.valid(p) else None


# ----------------------------------------------------------------------------- day


def day_log(rep: str, day=None, create: bool = False):
	day = getdate(day or today())
	name = f"DAY-{rep}-{day}"
	if frappe.db.exists("SFA Day Log", name):
		return frappe.get_doc("SFA Day Log", name)
	if not create:
		return None
	log = frappe.new_doc("SFA Day Log")
	log.update({"sales_rep": rep, "log_date": day})
	return log


def start_day(rep, lat=None, lng=None, odometer=None):
	log = day_log(rep.name, create=True)
	if log.start_time:
		frappe.throw(_("Your day has already started."))
	p = gps(lat, lng)
	log.update(
		{
			"start_time": now_datetime(),
			"start_latitude": p[0] if p else None,
			"start_longitude": p[1] if p else None,
			"start_odometer": flt(odometer) or None,
			"status": "Open",
		}
	)
	log.flags.ignore_permissions = True
	log.save()
	return log


def summarise_day(log) -> None:
	visits = frappe.get_all(
		"SFA Visit",
		filters={"sales_rep": log.sales_rep, "visit_date": log.log_date, "status": "Completed"},
		fields=[
			"outcome",
			"order_value",
			"collected_amount",
			"check_in_latitude",
			"check_in_longitude",
			"check_in_time",
			"no_order_reason",
		],
		order_by="check_in_time asc",
	)
	productive_reasons = set(
		frappe.get_all("SFA No Order Reason", filters={"counts_as_productive": 1}, pluck="name")
	)
	log.visits = len(visits)
	log.productive_visits = sum(
		1 for v in visits if v.outcome == "Order" or v.no_order_reason in productive_reasons
	)
	log.order_value = sum(flt(v.order_value) for v in visits)
	log.collections = sum(flt(v.collected_amount) for v in visits)
	plan = frappe.db.get_value(
		"SFA Journey Plan", planning.plan_name(log.sales_rep, log.log_date), "planned_count"
	)
	log.planned_visits = cint(plan)
	track = []
	if log.start_time and gps(log.start_latitude, log.start_longitude):
		track.append(
			(flt(log.start_latitude), flt(log.start_longitude), get_datetime(log.start_time).timestamp())
		)
	for v in visits:
		if gps(v.check_in_latitude, v.check_in_longitude) and v.check_in_time:
			track.append(
				(
					flt(v.check_in_latitude),
					flt(v.check_in_longitude),
					get_datetime(v.check_in_time).timestamp(),
				)
			)
	if log.end_time and gps(log.end_latitude, log.end_longitude):
		track.append((flt(log.end_latitude), flt(log.end_longitude), get_datetime(log.end_time).timestamp()))
	log.gps_km = geo.track_km(track)
	log.odometer_km = (
		max(0.0, flt(log.end_odometer) - flt(log.start_odometer))
		if log.end_odometer and log.start_odometer
		else 0
	)
	log.claim_km = kpis.claim_km(
		flt(log.gps_km), flt(log.odometer_km) or None, setting_float("odometer_tolerance", 10)
	)


def end_day(rep, lat=None, lng=None, odometer=None):
	log = day_log(rep.name)
	if not log or not log.start_time:
		frappe.throw(_("Start your day first."))
	if frappe.db.exists("SFA Visit", {"sales_rep": rep.name, "status": "Open"}):
		frappe.throw(_("Check out of your open visit first."))
	p = gps(lat, lng)
	log.update(
		{
			"end_time": now_datetime(),
			"end_latitude": p[0] if p else None,
			"end_longitude": p[1] if p else None,
			"end_odometer": flt(odometer) or log.end_odometer,
			"status": "Closed",
		}
	)
	log.flags.ignore_permissions = True
	log.save()
	return log


# ----------------------------------------------------------------------------- visits


def check_in(rep, outlet_name: str, lat=None, lng=None):
	open_visit = frappe.db.get_value("SFA Visit", {"sales_rep": rep.name, "status": "Open"})
	if open_visit:
		frappe.throw(_("Check out of visit {0} first.").format(open_visit))
	outlet = frappe.get_doc("SFA Outlet", outlet_name)
	if outlet.status == "Inactive":
		frappe.throw(_("{0} is inactive.").format(outlet.outlet_name))
	day = getdate(today())
	p = gps(lat, lng)
	centre = planning.point(outlet)
	visit = frappe.new_doc("SFA Visit")
	visit.update(
		{
			"sales_rep": rep.name,
			"outlet": outlet.name,
			"visit_date": day,
			"check_in_time": now_datetime(),
			"check_in_latitude": p[0] if p else None,
			"check_in_longitude": p[1] if p else None,
			"gps_missing": 0 if p else 1,
			"status": "Open",
		}
	)
	if p and centre:
		inside, metres = geo.within(p, centre, planning.geofence(outlet))
		visit.within_geofence = 1 if inside else 0
		visit.distance_from_outlet = metres
	elif p and not centre:
		# the first GPS check-in places a new outlet on the map
		frappe.db.set_value(
			"SFA Outlet", outlet.name, {"latitude": p[0], "longitude": p[1], "location_verified": 1}
		)
		visit.within_geofence = 1
	plan_name = planning.plan_name(rep.name, day)
	if frappe.db.exists("SFA Journey Plan", plan_name):
		visit.journey_plan = plan_name
	visit.flags.ignore_permissions = True
	visit.insert()
	if visit.journey_plan:
		plan = frappe.get_doc("SFA Journey Plan", plan_name)
		row = next((v for v in plan.visits if v.outlet == outlet.name), None)
		if row:
			row.status, row.visit = "Visited", visit.name
		else:
			plan.append(
				"visits", {"outlet": outlet.name, "status": "Visited", "visit": visit.name, "unplanned": 1}
			)
			visit.db_set("unplanned", 1)
		plan.flags.ignore_permissions = True
		plan.save()
	elif not frappe.db.exists("SFA Journey Plan", plan_name):
		visit.db_set("unplanned", 1)
	return visit


def place_order(visit, lines: list[dict]):
	from sales_forge.utils import scheme_ops
	from sales_forge.utils.erpnext import item_prices, make_order, price_list_for

	if visit.status != "Open":
		frappe.throw(_("The visit is closed."))
	if visit.sales_order or visit.sales_invoice:
		frappe.throw(_("This visit already has an order."))
	if not visit.within_geofence and not setting_int("allow_order_outside_fence"):
		frappe.throw(
			_("You checked in {0} m from the outlet; orders must be taken at the outlet.").format(
				int(visit.distance_from_outlet or 0)
			)
		)
	outlet = frappe.get_doc("SFA Outlet", visit.outlet)
	if not outlet.customer:
		frappe.throw(
			_("{0} is not approved yet, so it has no customer to order for.").format(outlet.outlet_name)
		)
	rep = frappe.get_doc("SFA Sales Rep", visit.sales_rep)
	prices = item_prices([line["item_code"] for line in lines], price_list_for(outlet.customer))
	priced = scheme_ops.price(lines, outlet, visit.visit_date, prices)
	doc = make_order(visit, rep, outlet, priced)
	free_rates = item_prices([f["item_code"] for f in priced["free"]], price_list_for(outlet.customer))
	scheme_ops.record_usage(priced, free_rates)
	field = "sales_invoice" if doc.doctype == "Sales Invoice" else "sales_order"
	visit.db_set(
		{
			field: doc.name,
			"order_value": doc.base_net_total,
			"order_lines": len(priced["lines"]),
			"outcome": "Order",
		}
	)
	return doc


def check_out(
	visit, outcome: str | None = None, reason: str | None = None, notes: str | None = None, lat=None, lng=None
):
	if visit.status != "Open":
		frappe.throw(_("The visit is already closed."))
	if visit.sales_order or visit.sales_invoice:
		outcome = "Order"
	outcome = outcome or ("Collection Only" if visit.collection else None)
	if not outcome:
		frappe.throw(_("Say how the visit ended."))
	if outcome == "No Order" and not reason:
		frappe.throw(_("Pick the reason there was no order."))
	visit.outcome = outcome
	visit.no_order_reason = reason if outcome == "No Order" else None
	if notes:
		visit.notes = notes
	visit.check_out_time = now_datetime()
	visit.status = "Completed"
	visit.flags.ignore_permissions = True
	visit.save()
	planning.refresh_outlet(visit.outlet)
	return visit


def duration(visit) -> float:
	if visit.check_in_time and visit.check_out_time:
		return round(time_diff_in_seconds(visit.check_out_time, visit.check_in_time) / 60, 1)
	return 0.0


# ----------------------------------------------------------------------------- collections


def cash_in_hand(rep: str) -> float:
	return flt(
		frappe.db.sql(
			"""select sum(amount) from `tabSFA Collection`
			where sales_rep = %s and docstatus = 1 and mode = 'Cash' and status = 'Collected'""",
			rep,
		)[0][0]
	)


def refresh_cash(rep: str) -> None:
	frappe.db.set_value("SFA Sales Rep", rep, "cash_in_hand", cash_in_hand(rep), update_modified=False)


def collect(visit, amount, mode: str = "Cash", reference_no: str | None = None, reference_date=None):
	if visit.status != "Open":
		frappe.throw(_("The visit is closed."))
	doc = frappe.get_doc(
		{
			"doctype": "SFA Collection",
			"sales_rep": visit.sales_rep,
			"outlet": visit.outlet,
			"collection_date": visit.visit_date,
			"amount": flt(amount),
			"mode": mode,
			"reference_no": reference_no,
			"reference_date": reference_date,
			"visit": visit.name,
		}
	)
	doc.flags.ignore_permissions = True
	doc.insert()
	doc.submit()
	visit.db_set({"collection": doc.name, "collected_amount": flt(visit.collected_amount) + flt(amount)})
	return doc


# ----------------------------------------------------------------------------- the field app


def today_data(rep) -> dict:
	day = getdate(today())
	log = day_log(rep.name)
	plan_name = planning.plan_name(rep.name, day)
	stops = []
	if frappe.db.exists("SFA Journey Plan", plan_name):
		plan = frappe.get_doc("SFA Journey Plan", plan_name)
		info = {
			o.name: o
			for o in frappe.get_all(
				"SFA Outlet",
				filters={"name": ["in", [v.outlet for v in plan.visits] or [""]]},
				fields=[
					"name",
					"outlet_name",
					"latitude",
					"longitude",
					"last_visit_date",
					"channel",
					"outlet_class",
					"customer",
					"status",
				],
			)
		}
		for v in plan.visits:
			o = info.get(v.outlet) or frappe._dict()
			stops.append(
				{
					"row": v.name,
					"outlet": v.outlet,
					"outlet_name": o.outlet_name or v.outlet,
					"status": v.status,
					"visit": v.visit,
					"unplanned": v.unplanned,
					"lat": o.latitude,
					"lng": o.longitude,
					"last_visit": o.last_visit_date,
					"approved": bool(o.customer),
					"channel": o.channel,
				}
			)
	open_visit = frappe.db.get_value(
		"SFA Visit",
		{"sales_rep": rep.name, "status": "Open"},
		[
			"name",
			"outlet",
			"outlet_name",
			"within_geofence",
			"distance_from_outlet",
			"sales_order",
			"sales_invoice",
			"order_value",
			"collected_amount",
			"gps_missing",
		],
		as_dict=True,
	)
	return {
		"rep": {
			"name": rep.name,
			"rep_name": rep.rep_name,
			"van_sales": rep.van_sales,
			"cash_in_hand": cash_in_hand(rep.name),
		},
		"day": {"started": bool(log and log.start_time), "closed": bool(log and log.status == "Closed")},
		"plan": plan_name if stops else None,
		"stops": stops,
		"open_visit": open_visit,
		"reasons": frappe.get_all("SFA No Order Reason", pluck="name", order_by="name"),
		"fence_required": not setting_int("allow_order_outside_fence"),
	}


def catalog(rep, outlet_name: str, search: str | None = None) -> list[dict]:
	from sales_forge.utils.erpnext import item_prices, price_list_for, stock, warehouse_for

	outlet = frappe.get_doc("SFA Outlet", outlet_name)
	price_list = price_list_for(outlet.customer)
	filters = {"disabled": 0, "is_sales_item": 1, "has_variants": 0}
	or_filters = {"name": ["like", f"%{search}%"], "item_name": ["like", f"%{search}%"]} if search else None
	items = frappe.get_all(
		"Item",
		filters=filters,
		or_filters=or_filters,
		fields=["name", "item_name", "item_group", "stock_uom"],
		limit=60,
		order_by="item_name",
	)
	codes = [i.name for i in items]
	prices = item_prices(codes, price_list)
	on_hand = stock(codes, warehouse_for(rep))
	return [
		dict(i, rate=flt(prices[i.name]), stock=flt(on_hand.get(i.name))) for i in items if i.name in prices
	]
