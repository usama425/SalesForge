"""Integration tests for SalesForge (need a site with ERPNext):
bench --site <site> run-tests --app sales_forge --module sales_forge.tests.test_sales_forge"""

import frappe
from frappe.utils import add_days, getdate, nowdate

try:
	from frappe.tests import IntegrationTestCase
except ImportError:  # Frappe v14
	from frappe.tests.utils import FrappeTestCase as IntegrationTestCase

from sales_forge.utils import field, planning, targets
from sales_forge.utils.settings import clear_cache

ITEM, FREE = "_SF Test Soap", "_SF Test Gift"
REP_USER = "_sf.rep@test.example.com"
HERE = (24.8607, 67.0011)


def price_list():
	return frappe.db.get_single_value("SalesForge Settings", "selling_price_list") or frappe.db.get_value(
		"Price List", {"selling": 1}
	)


def ensure_masters():
	group = frappe.db.get_value("Item Group", {"is_group": 0}) or "All Item Groups"
	for code, rate in ((ITEM, 10), (FREE, 2)):
		if not frappe.db.exists("Item", code):
			frappe.get_doc(
				{
					"doctype": "Item",
					"item_code": code,
					"item_name": code,
					"item_group": group,
					"stock_uom": "Nos",
					"is_sales_item": 1,
				}
			).insert()
		if not frappe.db.exists("Item Price", {"item_code": code, "price_list": price_list()}):
			frappe.get_doc(
				{
					"doctype": "Item Price",
					"item_code": code,
					"price_list": price_list(),
					"price_list_rate": rate,
					"selling": 1,
				}
			).insert()
	if not frappe.db.exists("User", REP_USER):
		frappe.get_doc(
			{"doctype": "User", "email": REP_USER, "first_name": "Rep", "send_welcome_email": 0}
		).insert()
	if not frappe.db.exists("SFA Sales Rep", REP_USER):
		frappe.get_doc(
			{
				"doctype": "SFA Sales Rep",
				"rep_name": "Test Rep",
				"user": REP_USER,
				"home_latitude": HERE[0] - 0.01,
				"home_longitude": HERE[1],
			}
		).insert()
	frappe.db.set_single_value(
		"SalesForge Settings",
		{
			"selling_price_list": price_list(),
			"submit_orders": 0,
			"allow_order_outside_fence": 0,
			"geofence_metres": 150,
			"cash_limit": 0,
		},
	)
	clear_cache()


def outlet(name, lat=HERE[0], lng=HERE[1], approve=True):
	existing = frappe.db.get_value("SFA Outlet", {"outlet_name": name})
	doc = (
		frappe.get_doc("SFA Outlet", existing)
		if existing
		else frappe.get_doc(
			{
				"doctype": "SFA Outlet",
				"outlet_name": name,
				"latitude": lat,
				"longitude": lng,
				"outlet_class": "A",
			}
		).insert()
	)
	if approve and doc.status != "Active":
		doc.approve()
	return doc


class SalesForgeTestCase(IntegrationTestCase):
	def setUp(self):
		frappe.set_user("Administrator")
		ensure_masters()
		self.rep = frappe.get_doc("SFA Sales Rep", REP_USER)
		frappe.db.delete("SFA Visit", {"sales_rep": REP_USER, "status": "Open"})
		self.addCleanup(clear_cache)


class TestOutletsAndBeats(SalesForgeTestCase):
	def test_approval_makes_customer(self):
		o = outlet("_SF Approve Me", approve=False)
		self.assertEqual(o.status, "Prospect")
		customer = o.approve()
		self.assertEqual(frappe.db.get_value("Customer", customer, "sfa_outlet"), o.name)
		self.assertEqual(frappe.db.get_value("SFA Outlet", o.name, "status"), "Active")

	def test_route_is_optimised_and_outlets_belong_to_one_beat(self):
		names = [
			outlet(f"_SF Route {i}", HERE[0], HERE[1] + d, approve=False).name
			for i, d in enumerate((0.03, 0.01, 0.02))
		]
		for b in frappe.get_all("SFA Beat", filters={"beat_name": ["like", "_SF Beat%"]}, pluck="name"):
			frappe.delete_doc("SFA Beat", b, force=True)
		beat = frappe.get_doc(
			{
				"doctype": "SFA Beat",
				"beat_name": "_SF Beat A",
				"sales_rep": REP_USER,
				"weekday": "Monday",
				"outlets": [{"outlet": n} for n in names],
			}
		).insert()
		before = beat.total_km
		beat.optimise_route()
		beat.reload()
		self.assertLessEqual(beat.total_km, before)
		self.assertEqual([r.outlet for r in beat.outlets], [names[1], names[2], names[0]])
		self.assertEqual(frappe.db.get_value("SFA Outlet", names[0], "beat"), beat.name)
		with self.assertRaises(frappe.ValidationError):
			frappe.get_doc(
				{
					"doctype": "SFA Beat",
					"beat_name": "_SF Beat B",
					"sales_rep": REP_USER,
					"weekday": "Tuesday",
					"outlets": [{"outlet": names[0]}],
				}
			).insert()
		monday = getdate(nowdate())
		monday = add_days(monday, 7 - monday.weekday())
		self.assertGreaterEqual(planning.make_plans(monday, 7), 1)
		plan = frappe.get_doc("SFA Journey Plan", planning.plan_name(REP_USER, monday))
		self.assertEqual(len(plan.visits), 3)


class TestVisits(SalesForgeTestCase):
	def test_geofence_and_unplanned(self):
		o = outlet("_SF Fence")
		inside = field.check_in(self.rep, o.name, HERE[0] + 0.0003, HERE[1])
		self.assertTrue(inside.within_geofence)
		self.assertTrue(inside.unplanned)
		with self.assertRaises(frappe.ValidationError):
			field.check_in(self.rep, o.name, *HERE)
		with self.assertRaises(frappe.ValidationError):
			field.check_out(inside, "No Order")
		field.check_out(inside, "No Order", "Shop closed")
		far = field.check_in(self.rep, o.name, HERE[0] + 0.01, HERE[1])
		self.assertFalse(far.within_geofence)
		self.assertGreater(far.distance_from_outlet, 1000)
		with self.assertRaises(frappe.ValidationError):
			field.place_order(far, [{"item_code": ITEM, "qty": 1}])
		field.check_out(far, "No Order", "Shop closed")

	def test_order_with_schemes(self):
		if not frappe.db.exists("SFA Scheme", "_SF Free Gift"):
			frappe.get_doc(
				{
					"doctype": "SFA Scheme",
					"scheme_name": "_SF Free Gift",
					"scheme_type": "Free Item",
					"valid_from": add_days(nowdate(), -1),
					"valid_to": add_days(nowdate(), 30),
					"items": ITEM,
					"slabs": [{"min_qty": 10, "free_item": FREE, "free_qty": 1}],
				}
			).insert()
		o = outlet("_SF Buyer")
		visit = field.check_in(self.rep, o.name, *HERE)
		order = field.place_order(visit, [{"item_code": ITEM, "qty": 20}])
		self.assertEqual(order.doctype, "Sales Order")
		self.assertEqual(order.sfa_visit, visit.name)
		free = [r for r in order.items if r.is_free_item]
		self.assertEqual((free[0].item_code, free[0].qty, free[0].rate), (FREE, 2, 0))
		self.assertEqual(order.net_total, 200)
		self.assertIn("_SF Free Gift", order.sfa_schemes)
		visit.reload()
		self.assertEqual(visit.outcome, "Order")
		with self.assertRaises(frappe.ValidationError):
			field.place_order(visit, [{"item_code": ITEM, "qty": 1}])
		self.assertGreaterEqual(frappe.db.get_value("SFA Scheme", "_SF Free Gift", "times_used"), 1)
		field.check_out(visit)
		self.assertEqual(frappe.db.get_value("SFA Outlet", o.name, "last_order_date"), getdate(nowdate()))


class TestCash(SalesForgeTestCase):
	def test_collection_limit_and_deposit(self):
		if not frappe.db.get_single_value("SalesForge Settings", "cash_account"):
			self.skipTest("No cash account on this site")
		o = outlet("_SF Payer")
		visit = field.check_in(self.rep, o.name, *HERE)
		c = field.collect(visit, 40, "Cash")
		self.assertTrue(c.payment_entry)
		self.assertEqual(frappe.db.get_value("Payment Entry", c.payment_entry, "sfa_collection"), c.name)
		frappe.db.set_single_value("SalesForge Settings", "cash_limit", field.cash_in_hand(REP_USER) + 10)
		clear_cache()
		with self.assertRaises(frappe.ValidationError):
			field.collect(visit, 20, "Cash")
		field.check_out(visit, "Collection Only")
		deposit = frappe.get_doc(
			{"doctype": "SFA Cash Deposit", "sales_rep": REP_USER, "lines": [{"collection": c.name}]}
		).insert()
		deposit.submit()
		self.assertEqual(frappe.db.get_value("SFA Collection", c.name, "status"), "Deposited")


class TestTargetsAndClaims(SalesForgeTestCase):
	def test_target_statement_and_claim(self):
		o = outlet("_SF Target Shop")
		log = (
			field.start_day(self.rep, HERE[0] - 0.01, HERE[1], 1000)
			if not field.day_log(REP_USER)
			else field.day_log(REP_USER)
		)
		visit = field.check_in(self.rep, o.name, *HERE)
		field.place_order(visit, [{"item_code": ITEM, "qty": 5}])
		field.check_out(visit)
		log = field.end_day(self.rep, HERE[0] - 0.01, HERE[1], 1003)
		self.assertGreaterEqual(log.visits, 1)
		self.assertGreaterEqual(log.gps_km, 2.2)
		self.assertLessEqual(log.claim_km, 3)
		name = "_SF Plan"
		if not frappe.db.exists("SFA Incentive Plan", name):
			frappe.get_doc(
				{
					"doctype": "SFA Incentive Plan",
					"plan_name": name,
					"base_amount": 100,
					"weight_revenue": 0,
					"weight_visits": 100,
					"weight_new_outlets": 0,
					"weight_collection": 0,
					"min_strike_rate": 101,
					"slabs": [{"min_achievement": 1, "payout_pct": 100}],
				}
			).insert()
		existing = frappe.db.get_value(
			"SFA Target", {"sales_rep": REP_USER, "month": getdate(nowdate()).replace(day=1)}
		)
		target = (
			frappe.get_doc("SFA Target", existing)
			if existing
			else frappe.get_doc(
				{
					"doctype": "SFA Target",
					"sales_rep": REP_USER,
					"month": nowdate(),
					"visits_target": 1,
					"incentive_plan": name,
				}
			).insert()
		)
		self.assertGreaterEqual(target.visits_achieved, 1)
		statement = frappe.get_doc("SFA Incentive Statement", targets.make_statement(target.name))
		self.assertTrue(statement.gated)
		self.assertEqual(statement.amount, 0)
		claim = frappe.get_doc(
			{"doctype": "SFA Travel Claim", "sales_rep": REP_USER, "month": nowdate()}
		).insert()
		self.assertIn(log.name, [d.day_log for d in claim.days])
		with self.assertRaises(frappe.ValidationError):
			frappe.get_doc(
				{"doctype": "SFA Travel Claim", "sales_rep": REP_USER, "month": nowdate()}
			).insert()
