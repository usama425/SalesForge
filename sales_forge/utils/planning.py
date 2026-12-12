"""Outlets, beats and journey plans on the database."""

from datetime import timedelta

import frappe
from frappe import _
from frappe.utils import add_days, cint, flt, getdate

from sales_forge.utils import beats as calc
from sales_forge.utils import geo
from sales_forge.utils.settings import setting_int, today

KMH = 25.0  # average town driving speed for the time estimate


def point(doc, lat="latitude", lng="longitude"):
	p = (flt(doc.get(lat)), flt(doc.get(lng)))
	return p if geo.valid(p) else None


def rep_for_user(user: str | None = None) -> str | None:
	return frappe.db.get_value("SFA Sales Rep", {"user": user or frappe.session.user, "is_active": 1})


# ----------------------------------------------------------------------------- outlets


def validate_outlet(doc) -> None:
	for field, low, high in (("latitude", -90, 90), ("longitude", -180, 180)):
		if doc.get(field) and not low <= flt(doc.get(field)) <= high:
			frappe.throw(
				_("{0} must be between {1} and {2}.").format(_(doc.meta.get_label(field)), low, high)
			)
	if doc.status == "Active" and not doc.customer:
		frappe.throw(_("Approve the outlet to make its customer before setting it active."))
	if doc.status == "Active" and not doc.activated_on:
		doc.activated_on = today()
	if doc.is_new() and not doc.onboarded_by:
		doc.onboarded_by = rep_for_user()


def refresh_outlet(name: str | None) -> None:
	if not name or not frappe.db.exists("SFA Outlet", name):
		return
	day = getdate(today())
	month_start = day.replace(day=1)
	row = frappe.db.sql(
		"""select max(visit_date), max(case when outcome = 'Order' then visit_date end),
			sum(visit_date >= %(m)s), sum(visit_date >= %(m)s and outcome = 'Order'),
			avg(case when outcome = 'Order' and visit_date >= %(q)s then order_value end)
		from `tabSFA Visit` where outlet = %(o)s and status = 'Completed'""",
		{"o": name, "m": month_start, "q": add_days(day, -90)},
	)[0]
	frappe.db.set_value(
		"SFA Outlet",
		name,
		{
			"last_visit_date": row[0],
			"last_order_date": row[1],
			"visits_this_month": cint(row[2]),
			"orders_this_month": cint(row[3]),
			"average_order": flt(row[4]),
		},
		update_modified=False,
	)


def geofence(outlet) -> int:
	return cint(outlet.get("geofence_metres")) or setting_int("geofence_metres", 150)


# ----------------------------------------------------------------------------- beats


def validate_beat(doc) -> None:
	seen = set()
	for row in doc.outlets:
		if row.outlet in seen:
			frappe.throw(_("{0} is on the beat twice.").format(row.outlet_name or row.outlet))
		seen.add(row.outlet)
		other = frappe.db.get_value(
			"SFA Beat Outlet",
			{"outlet": row.outlet, "parent": ["!=", doc.name or ""], "parenttype": "SFA Beat"},
			"parent",
		)
		if other and frappe.db.get_value("SFA Beat", other, "is_active"):
			frappe.throw(_("{0} is already on beat {1}.").format(row.outlet_name or row.outlet, other))
	if doc.frequency == "Monthly" and not 1 <= cint(doc.week_of_month) <= 4:
		frappe.throw(_("The week of the month must be 1 to 4."))
	if doc.frequency == "Fortnightly" and not doc.anchor_date:
		doc.anchor_date = today()
	measure(doc)


def outlet_points(doc) -> list:
	names = [r.outlet for r in doc.outlets]
	rows = {
		r.name: r
		for r in frappe.get_all(
			"SFA Outlet",
			filters={"name": ["in", names or [""]]},
			fields=["name", "latitude", "longitude", "outlet_class"],
		)
	}
	return [(row, rows.get(row.outlet)) for row in doc.outlets]


def start_point(doc):
	rep = frappe.db.get_value(
		"SFA Sales Rep", doc.sales_rep, ["home_latitude", "home_longitude"], as_dict=True
	)
	return point(rep, "home_latitude", "home_longitude") if rep else None


def measure(doc) -> None:
	previous = start_point(doc)
	total = 0.0
	minutes = 0.0
	class_minutes = dict(
		frappe.get_all("SFA Outlet Class", fields=["name", "min_visit_minutes"], as_list=True)
	)
	for row, outlet in outlet_points(doc):
		here = point(outlet) if outlet else None
		row.distance_from_previous = round(geo.haversine(previous, here), 2) if previous and here else 0
		total += row.distance_from_previous
		minutes += cint(class_minutes.get(outlet.outlet_class) if outlet else 0) or 10
		previous = here or previous
	doc.total_km = round(total, 2)
	doc.outlet_count = len(doc.outlets)
	doc.estimated_hours = round(total / KMH + minutes / 60, 1)


def optimise(doc) -> float:
	"""Reorder the outlets for the shortest drive from the rep's start point; outlets without a location
	go last in their current order."""
	pairs = outlet_points(doc)
	located = [(row, point(o)) for row, o in pairs if o and point(o)]
	unlocated = [row for row, o in pairs if not (o and point(o))]
	order, km = geo.optimise([p for _r, p in located], start=start_point(doc))
	rows = [located[i][0] for i in order] + unlocated
	doc.set("outlets", [])
	for row in rows:
		doc.append("outlets", {"outlet": row.outlet, "outlet_name": row.outlet_name})
	doc.save()
	return km


def link_outlets(doc) -> None:
	frappe.db.sql("update `tabSFA Outlet` set beat = null where beat = %s", doc.name)
	if doc.is_active:
		for row in doc.outlets:
			frappe.db.set_value("SFA Outlet", row.outlet, "beat", doc.name, update_modified=False)


# ----------------------------------------------------------------------------- journey plans


def plan_name(rep: str, day) -> str:
	return f"JP-{rep}-{getdate(day)}"


def make_plans(start=None, days: int = 7) -> int:
	"""Journey plans for every active beat that runs in the next `days` days. Plans that have not started
	are refreshed from the beat; started ones are left alone."""
	start = getdate(start or today())
	count = 0
	for beat in frappe.get_all(
		"SFA Beat",
		filters={"is_active": 1},
		fields=["name", "sales_rep", "frequency", "weekday", "anchor_date", "week_of_month"],
	):
		for day in calc.dates_in_range(
			start,
			start + timedelta(days=days - 1),
			beat.frequency,
			beat.weekday,
			getdate(beat.anchor_date) if beat.anchor_date else None,
			cint(beat.week_of_month) or 1,
		):
			if make_plan(beat.name, beat.sales_rep, day):
				count += 1
	return count


def make_plan(beat: str, rep: str, day) -> bool:
	outlets = frappe.get_all(
		"SFA Beat Outlet",
		filters={"parent": beat, "parenttype": "SFA Beat"},
		fields=["outlet"],
		order_by="idx",
	)
	active = set(
		frappe.get_all(
			"SFA Outlet",
			filters={"status": ["!=", "Inactive"], "name": ["in", [o.outlet for o in outlets] or [""]]},
			pluck="name",
		)
	)
	name = plan_name(rep, day)
	if frappe.db.exists("SFA Journey Plan", name):
		plan = frappe.get_doc("SFA Journey Plan", name)
		if plan.status != "Planned" or any(v.status != "Planned" for v in plan.visits):
			return False
	else:
		plan = frappe.new_doc("SFA Journey Plan")
		plan.update({"sales_rep": rep, "plan_date": day})
	plan.beat = beat
	plan.set("visits", [])
	for i, o in enumerate([o for o in outlets if o.outlet in active], start=1):
		plan.append("visits", {"sequence": i, "outlet": o.outlet, "status": "Planned"})
	plan.flags.ignore_permissions = True
	plan.save()
	return True


def refresh_plan(doc) -> None:
	planned = [v for v in doc.visits if not v.unplanned]
	doc.planned_count = len(planned)
	doc.visited_count = sum(1 for v in planned if v.status == "Visited")
	doc.coverage = calc.coverage(doc.planned_count, doc.visited_count) or 0
	if getdate(doc.plan_date) < getdate(today()) or (planned and all(v.status != "Planned" for v in planned)):
		doc.status = "Completed"
	elif any(v.status != "Planned" for v in doc.visits):
		doc.status = "In Progress"
	else:
		doc.status = "Planned"
