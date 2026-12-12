"""Nightly SalesForge work: journey plans for the week ahead, stale visits, targets and outlet activity."""

import frappe
from frappe.utils import add_days, getdate, now_datetime

from sales_forge.utils.settings import today


def daily():
	steps = (
		("journey plans", plans),
		("stale visits", close_stale_visits),
		("targets", targets),
		("outlets", outlets),
	)
	for label, step in steps:
		try:
			step()
			if not frappe.flags.in_test:
				frappe.db.commit()
		except Exception:
			if not frappe.flags.in_test:
				frappe.db.rollback()
			frappe.log_error(title=f"SalesForge daily: {label}")
			if frappe.flags.in_test:
				raise


def plans():
	from sales_forge.utils.planning import make_plans

	return make_plans(today(), 7)


def close_stale_visits():
	"""Visits left open from an earlier day are closed without an outcome so the rep can start fresh."""
	count = 0
	for name in frappe.get_all(
		"SFA Visit", filters={"status": "Open", "visit_date": ["<", today()]}, pluck="name"
	):
		frappe.db.set_value(
			"SFA Visit",
			name,
			{
				"status": "Completed",
				"check_out_time": now_datetime(),
				"notes": "Closed automatically: not checked out.",
			},
		)
		count += 1
	return count


def targets():
	from sales_forge.utils.targets import recompute_month

	day = getdate(today())
	count = recompute_month(day)
	if day.day <= 3:
		count += recompute_month(add_days(day.replace(day=1), -1))
	return count


def outlets():
	"""Monthly visit counts start again on the first of the month."""
	from sales_forge.utils.planning import refresh_outlet

	if getdate(today()).day != 1:
		return 0
	names = frappe.get_all("SFA Outlet", filters={"visits_this_month": [">", 0]}, pluck="name")
	for name in names:
		refresh_outlet(name)
	return len(names)
