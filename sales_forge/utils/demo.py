"""Demo data: four products with prices, two reps, two dozen outlets around two town centres, four beats
with optimised routes, three schemes, three weeks of journey plans, visits, orders, collections and day
logs played through the real code, targets with an incentive plan and statement, and a travel claim.

Orders are submitted Sales Orders when ERPNext accepts them (and drafts otherwise); revenue targets then
count orders. Collections are made only when the cash account is set."""

import random
from datetime import datetime, time, timedelta

import frappe
from frappe import _
from frappe.utils import add_days, add_months, getdate, nowdate

from sales_forge.utils import field, planning, targets
from sales_forge.utils.settings import clear_cache, setting

ITEMS = [
	("SF-SOAP-100", "Beauty soap 100 g", 1.2),
	("SF-COLA-500", "Cola 500 ml", 0.8),
	("SF-RICE-5KG", "Basmati rice 5 kg", 9.5),
	("SF-TEA-250", "Black tea 250 g", 3.4),
]
CENTRES = [(24.8607, 67.0011), (24.9180, 67.0971)]
SHOPS = ["Al-Noor Store", "City Mart", "Fresh Corner", "Hilal Traders", "Star Grocers", "Madina General", "Green Leaf", "Quick Stop",
	"Royal Kiryana", "Family Bazaar", "Corner Pharmacy", "Sunrise Mart"]  # fmt: skip


def load() -> str:
	if frappe.db.exists("Item", ITEMS[0][0]):
		return _("The demo data is already there.")
	rng = random.Random(22)
	today = getdate(nowdate())
	price_list = setting("selling_price_list") or frappe.db.get_value("Price List", {"selling": 1})
	if not price_list:
		frappe.throw(_("Create a selling price list first."))
	frappe.db.set_single_value(
		"SalesForge Settings",
		{
			"selling_price_list": price_list,
			"submit_orders": 1,
			"count_invoices": 0,
			"mileage_rate": 0.3,
			"daily_allowance": 5,
		},
	)
	clear_cache()
	items(price_list)
	reps = make_reps()
	outlets = make_outlets(rng, reps)
	beats = make_beats(reps, outlets)
	schemes(today)
	visits = play(rng, reps, today)
	month_targets(reps, today)
	frappe.flags.sales_forge_today = None
	planning.make_plans(today, 7)
	for rep in reps:
		claim = frappe.get_doc(
			{
				"doctype": "SFA Travel Claim",
				"sales_rep": rep,
				"month": add_months(today, -1) if today.day < 10 else today,
			}
		)
		claim.insert(ignore_permissions=True)
	frappe.flags.sales_forge_today = None
	clear_cache()
	return _("Demo data created: {0} reps, {1} outlets, {2} beats and {3} visits.").format(
		len(reps), len(outlets), len(beats), visits
	)


def items(price_list):
	group = frappe.db.get_value("Item Group", {"is_group": 0}) or "All Item Groups"
	for code, name, rate in ITEMS:
		frappe.get_doc(
			{
				"doctype": "Item",
				"item_code": code,
				"item_name": name,
				"item_group": group,
				"stock_uom": "Nos",
				"is_stock_item": 1,
				"is_sales_item": 1,
			}
		).insert(ignore_permissions=True)
		frappe.get_doc(
			{
				"doctype": "Item Price",
				"item_code": code,
				"price_list": price_list,
				"price_list_rate": rate,
				"selling": 1,
			}
		).insert(ignore_permissions=True)


def make_reps() -> list[str]:
	out = []
	for first, centre in (("Ravi", CENTRES[0]), ("Sana", CENTRES[1])):
		email = f"{first.lower()}.rep@salesforge.example.com"
		if not frappe.db.exists("User", email):
			user = frappe.get_doc(
				{
					"doctype": "User",
					"email": email,
					"first_name": first,
					"last_name": "Demo",
					"send_welcome_email": 0,
				}
			)
			user.insert(ignore_permissions=True)
		rep = frappe.get_doc(
			{
				"doctype": "SFA Sales Rep",
				"rep_name": f"{first} Demo",
				"user": email,
				"territory": setting("territory"),
				"home_latitude": centre[0] - 0.01,
				"home_longitude": centre[1] - 0.01,
			}
		)
		rep.insert(ignore_permissions=True)
		out.append(rep.name)
	return out


def make_outlets(rng, reps) -> list[str]:
	out = []
	for i in range(24):
		centre = CENTRES[i % 2]
		o = frappe.get_doc(
			{
				"doctype": "SFA Outlet",
				"outlet_name": f"{SHOPS[i % len(SHOPS)]} {i + 1}",
				"channel": "Pharmacy"
				if i % 11 == 10
				else rng.choice(["Retail", "Retail", "Wholesale", "Supermarket"]),
				"outlet_class": rng.choice(["A", "B", "B", "C"]),
				"territory": setting("territory"),
				"latitude": round(centre[0] + rng.uniform(-0.02, 0.02), 6),
				"longitude": round(centre[1] + rng.uniform(-0.02, 0.02), 6),
				"owner_name": f"Owner {i + 1}",
				"phone": f"+92 300 {1000000 + i}",
				"onboarded_by": reps[i % 2],
			}
		)
		o.insert(ignore_permissions=True)
		if i < 20:
			o.approve()
			frappe.db.set_value(
				"SFA Outlet", o.name, "activated_on", add_days(nowdate(), -rng.randint(10, 90))
			)
		out.append(o.name)
	return out


def make_beats(reps, outlets) -> list[str]:
	out = []
	days = [("Monday", "Wednesday"), ("Tuesday", "Thursday")]
	for r, rep in enumerate(reps):
		mine = [o for i, o in enumerate(outlets) if i % 2 == r]
		for b, day in enumerate(days[r]):
			beat = frappe.get_doc(
				{
					"doctype": "SFA Beat",
					"beat_name": f"{frappe.db.get_value('SFA Sales Rep', rep, 'rep_name')} {day}",
					"sales_rep": rep,
					"frequency": "Weekly",
					"weekday": day,
					"outlets": [{"outlet": o} for o in mine[b::2]],
				}
			)
			beat.insert(ignore_permissions=True)
			beat.optimise_route()
			out.append(beat.name)
	return out


def schemes(today):
	start, end = add_days(today, -60), add_days(today, 60)
	frappe.get_doc(
		{
			"doctype": "SFA Scheme",
			"scheme_name": "Soap 12+1",
			"scheme_type": "Free Item",
			"valid_from": start,
			"valid_to": end,
			"items": "SF-SOAP-100",
			"slabs": [{"min_qty": 12, "free_item": "SF-SOAP-100", "free_qty": 1}],
		}
	).insert(ignore_permissions=True)
	frappe.get_doc(
		{
			"doctype": "SFA Scheme",
			"scheme_name": "Cola Volume",
			"scheme_type": "Quantity Slab",
			"valid_from": start,
			"valid_to": end,
			"items": "SF-COLA-500",
			"slabs": [{"min_qty": 24, "discount_pct": 4}, {"min_qty": 48, "discount_pct": 8}],
		}
	).insert(ignore_permissions=True)
	frappe.get_doc(
		{
			"doctype": "SFA Scheme",
			"scheme_name": "Big Basket",
			"scheme_type": "Value Slab",
			"valid_from": start,
			"valid_to": end,
			"budget": 500,
			"slabs": [{"min_amount": 150, "discount_pct": 2}],
		}
	).insert(ignore_permissions=True)


def at(day, minutes: int):
	return datetime.combine(getdate(day), time(9, 0)) + timedelta(minutes=minutes)


def play(rng, reps, today) -> int:
	visits = 0
	collect = bool(setting("cash_account"))
	for back in range(21, 0, -1):
		day = getdate(add_days(today, -back))
		frappe.flags.sales_forge_today = day
		planning.make_plans(day, 1)
		for rep_name in reps:
			plan = planning.plan_name(rep_name, day)
			if not frappe.db.exists("SFA Journey Plan", plan):
				continue
			rep = frappe.get_doc("SFA Sales Rep", rep_name)
			log = field.day_log(rep_name, day, create=True)
			log.update(
				{
					"start_time": at(day, 0),
					"start_latitude": rep.home_latitude,
					"start_longitude": rep.home_longitude,
					"start_odometer": 10000 + back * 60,
				}
			)
			log.insert(ignore_permissions=True)
			minute = 20
			for row in frappe.get_doc("SFA Journey Plan", plan).visits:
				if rng.random() < 0.12:
					continue
				outlet = frappe.get_doc("SFA Outlet", row.outlet)
				jitter = 0.0004 if rng.random() < 0.9 else 0.004
				lat, lng = (
					outlet.latitude + rng.uniform(-jitter, jitter),
					outlet.longitude + rng.uniform(-jitter, jitter),
				)
				visit = field.check_in(rep, outlet.name, lat, lng)
				visit.db_set({"check_in_time": at(day, minute), "visit_date": day})
				visit.reload()
				outcome, reason = (
					"No Order",
					rng.choice(["Enough stock", "Owner not available", "Price too high"]),
				)
				if outlet.customer and rng.random() < 0.65 and visit.within_geofence:
					lines = [
						{"item_code": code, "qty": rng.choice([6, 12, 24, 48])}
						for code, *_r in rng.sample(ITEMS, rng.randint(1, 3))
					]
					frappe.db.savepoint("sfa_demo_order")
					try:
						field.place_order(visit, lines)
						outcome, reason = "Order", None
					except Exception:
						frappe.db.rollback(save_point="sfa_demo_order")
						frappe.db.set_single_value("SalesForge Settings", "submit_orders", 0)
						clear_cache()
					visit.reload()
				if collect and outlet.customer and rng.random() < 0.3:
					frappe.db.savepoint("sfa_demo_collect")
					try:
						field.collect(visit, rng.choice([20, 35, 50]), "Cash")
						visit.reload()
						if outcome == "No Order":
							outcome, reason = "Collection Only", None
					except Exception:
						frappe.db.rollback(save_point="sfa_demo_collect")
						collect = False
				field.check_out(visit, outcome, reason)
				visit.db_set({"check_out_time": at(day, minute + rng.randint(8, 25))})
				minute += rng.randint(30, 50)
				visits += 1
			log.reload()
			log.update(
				{
					"end_time": at(day, minute + 30),
					"end_latitude": rep.home_latitude,
					"end_longitude": rep.home_longitude,
					"end_odometer": 10000 + back * 60 + rng.randint(30, 55),
					"status": "Closed",
				}
			)
			log.save(ignore_permissions=True)
	return visits


def month_targets(reps, today):
	plan = frappe.get_doc(
		{
			"doctype": "SFA Incentive Plan",
			"plan_name": "Field Rep Monthly",
			"base_amount": 300,
			"accelerator": 1,
			"cap_pct": 150,
			"min_strike_rate": 40,
			"slabs": [
				{"min_achievement": 70, "payout_pct": 40},
				{"min_achievement": 90, "payout_pct": 80},
				{"min_achievement": 100, "payout_pct": 100},
			],
		}
	).insert(ignore_permissions=True)
	for month in (add_months(today, -1), today):
		for rep in reps:
			t = frappe.get_doc(
				{
					"doctype": "SFA Target",
					"sales_rep": rep,
					"month": month,
					"incentive_plan": plan.name,
					"revenue_target": 900,
					"visits_target": 40,
					"new_outlets_target": 3,
					"collection_target": 300,
				}
			)
			t.insert(ignore_permissions=True)
			if getdate(month).month != today.month:
				targets.make_statement(t.name)
