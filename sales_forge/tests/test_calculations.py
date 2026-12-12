"""Pure tests for geography, beat schedules, schemes and KPIs (no database needed).

Run with: bench --site <site> run-tests --app sales_forge --module sales_forge.tests.test_calculations
"""

import unittest
from datetime import date

from sales_forge.utils import beats, geo, kpis, schemes

KARACHI = (24.8607, 67.0011)
LAHORE = (31.5204, 74.3587)


class TestGeo(unittest.TestCase):
	def test_haversine(self):
		self.assertAlmostEqual(geo.haversine(KARACHI, LAHORE), 1030, delta=15)
		self.assertEqual(geo.haversine(KARACHI, KARACHI), 0)
		# one degree of latitude is about 111 km
		self.assertAlmostEqual(geo.haversine((0, 0), (1, 0)), 111.2, delta=0.2)

	def test_geofence(self):
		inside, metres = geo.within((24.8608, 67.0011), KARACHI, 50)
		self.assertTrue(inside)
		self.assertAlmostEqual(metres, 11.1, delta=0.5)
		self.assertFalse(geo.within((24.8650, 67.0011), KARACHI, 100)[0])

	def test_valid(self):
		self.assertTrue(geo.valid((24.8, 67.0)))
		self.assertFalse(geo.valid((0, 0)))
		self.assertFalse(geo.valid((None, 67)))
		self.assertFalse(geo.valid((95, 10)))

	def test_route_optimisation(self):
		# points on a line, given out of order
		pts = [(0, 0.03), (0, 0.01), (0, 0.04), (0, 0.02)]
		order, km = geo.optimise(pts, start=(0, 0))
		self.assertEqual(order, [1, 3, 0, 2])
		self.assertAlmostEqual(km, geo.haversine((0, 0), (0, 0.04)), places=2)
		bad = geo.route_length(pts, start=(0, 0))
		self.assertGreater(bad, km)
		self.assertEqual(geo.optimise([], None), ([], 0))

	def test_two_opt_fixes_a_crossing(self):
		square = [(0, 0), (1, 1), (1, 0), (0, 1)]
		crossed = geo.route_length(square)
		order = geo.two_opt(square, [0, 1, 2, 3])
		self.assertLess(geo.route_length([square[i] for i in order]), crossed)

	def test_track_skips_gps_jumps(self):
		track = [(1, 0, 0), (1, 0.01, 60), (5, 5, 70), (1, 0.02, 120), (0, 0, 130)]
		self.assertAlmostEqual(geo.track_km(track), geo.haversine((1, 0), (1, 0.02)), places=2)
		self.assertAlmostEqual(geo.track_km([(1, 0), (1, 0.01)]), 1.11, places=2)
		self.assertEqual(geo.centre([(0, 0), (2, 2), (4, 4)]), (3.0, 3.0))


class TestBeats(unittest.TestCase):
	def test_weekly_and_fortnightly(self):
		monday = date(2026, 12, 7)
		self.assertTrue(beats.occurs_on(monday, "Weekly", "Monday"))
		self.assertFalse(beats.occurs_on(monday, "Weekly", "Tuesday"))
		self.assertTrue(beats.occurs_on(monday, "Fortnightly", "Monday", anchor=date(2026, 11, 23)))
		self.assertFalse(beats.occurs_on(monday, "Fortnightly", "Monday", anchor=date(2026, 11, 30)))
		self.assertTrue(
			beats.occurs_on(date(2026, 12, 9), "Fortnightly", "Wednesday", anchor=date(2026, 11, 23))
		)

	def test_monthly(self):
		self.assertTrue(beats.occurs_on(date(2026, 12, 15), "Monthly", "Tuesday", week_of_month=3))
		self.assertFalse(beats.occurs_on(date(2026, 12, 8), "Monthly", "Tuesday", week_of_month=3))
		dates = beats.dates_in_range(date(2026, 12, 1), date(2026, 12, 31), "Weekly", "Friday")
		self.assertEqual([d.day for d in dates], [4, 11, 18, 25])

	def test_coverage_and_compliance(self):
		self.assertAlmostEqual(beats.visits_per_month("Weekly"), 4.333, places=2)
		self.assertEqual(beats.compliance(3, 4), 75.0)
		self.assertEqual(beats.compliance(6, 4), 100.0)
		self.assertIsNone(beats.compliance(3, 0))
		self.assertEqual(beats.coverage(10, 8), 80.0)
		today = date(2026, 12, 12)
		self.assertEqual(beats.days_since(date(2026, 12, 2), today), 10)
		self.assertTrue(beats.overdue(None, today, 7))
		self.assertTrue(beats.overdue(date(2026, 12, 1), today, 7))
		self.assertFalse(beats.overdue(date(2026, 12, 10), today, 7))


class TestSchemes(unittest.TestCase):
	outlet = {"channel": "Retail", "outlet_class": "A"}

	def free(self, **kw):
		s = {
			"name": "BUY10",
			"scheme_type": "Free Item",
			"items": ["SOAP"],
			"slabs": [{"min_qty": 10, "free_item": "SOAP", "free_qty": 1}],
		}
		s.update(kw)
		return s

	def test_free_item_repeats(self):
		r = schemes.apply([{"item_code": "SOAP", "qty": 25, "rate": 2}], [self.free()], self.outlet)
		self.assertEqual(r["free"][0]["qty"], 2)
		self.assertEqual(r["net"], 50)
		self.assertEqual(
			schemes.apply([{"item_code": "SOAP", "qty": 9, "rate": 2}], [self.free()], self.outlet)["free"],
			[],
		)

	def test_best_line_scheme_wins(self):
		slab = {
			"name": "QTY",
			"scheme_type": "Quantity Slab",
			"slabs": [{"min_qty": 10, "discount_pct": 5}, {"min_qty": 20, "discount_pct": 12}],
		}
		r = schemes.apply([{"item_code": "SOAP", "qty": 20, "rate": 2}], [self.free(), slab], self.outlet)
		# 12% of 40 = 4.8 beats two free soaps worth 4
		self.assertEqual(r["lines"][0]["scheme"], "QTY")
		self.assertEqual(r["lines"][0]["discount_pct"], 12)
		self.assertEqual(r["free"], [])
		self.assertEqual(r["net"], 35.2)

	def test_value_slab_compounds(self):
		value = {
			"name": "BIG",
			"scheme_type": "Value Slab",
			"slabs": [{"min_amount": 100, "discount_pct": 2}, {"min_amount": 300, "discount_pct": 5}],
		}
		slab = {"name": "QTY", "scheme_type": "Quantity Slab", "slabs": [{"min_qty": 10, "discount_pct": 10}]}
		r = schemes.apply([{"item_code": "OIL", "qty": 10, "rate": 40}], [value, slab], self.outlet)
		# 400 less 10% = 360, which reaches the 5% slab: 360 x 0.95 = 342
		self.assertEqual(r["order_scheme"], "BIG")
		self.assertEqual(r["net"], 342)
		self.assertEqual(r["discount"], 58)
		self.assertAlmostEqual(r["lines"][0]["discount_pct"], 14.5)

	def test_eligibility(self):
		wholesale = self.free(channels=["Wholesale"])
		self.assertEqual(
			schemes.apply([{"item_code": "SOAP", "qty": 20, "rate": 2}], [wholesale], self.outlet)["free"], []
		)
		grouped = {
			"name": "G",
			"scheme_type": "Quantity Slab",
			"item_groups": ["Drinks"],
			"slabs": [{"min_qty": 1, "discount_pct": 3}],
		}
		r = schemes.apply(
			[
				{"item_code": "COLA", "item_group": "Drinks", "qty": 2, "rate": 1},
				{"item_code": "SOAP", "item_group": "Soap", "qty": 2, "rate": 1},
			],
			[grouped],
			self.outlet,
		)
		self.assertEqual([x["discount_pct"] for x in r["lines"]], [3, 0])
		self.assertFalse(schemes.applies({"classes": ["B"]}, {"item_code": "X"}, self.outlet))


class TestKPIs(unittest.TestCase):
	def test_productivity(self):
		self.assertEqual(kpis.strike_rate(6, 10), 60.0)
		self.assertIsNone(kpis.strike_rate(0, 0))
		self.assertEqual(kpis.lines_per_call(18, 6), 3.0)
		self.assertEqual(kpis.average(300, 6), 50)
		self.assertEqual(kpis.achievement(90, 120), 75.0)

	def test_weighted_and_incentive(self):
		w = kpis.weighted_achievement(
			{"revenue": 110, "visits": 90, "collection": None},
			{"revenue": 60, "visits": 40, "collection": 20},
		)
		self.assertEqual(w, 102.0)
		self.assertEqual(kpis.weighted_achievement({"revenue": 400}, {"revenue": 1}), 150.0)
		slabs = [{"min_achievement": 80, "payout_pct": 50}, {"min_achievement": 100, "payout_pct": 100}]
		self.assertEqual(kpis.incentive(1000, 79, slabs)["amount"], 0)
		self.assertEqual(kpis.incentive(1000, 95, slabs)["amount"], 500)
		self.assertEqual(kpis.incentive(1000, 110, slabs, accelerator=2)["payout_pct"], 120)
		self.assertEqual(kpis.incentive(1000, 130, slabs, accelerator=2, cap_pct=150)["amount"], 1500)
		self.assertTrue(kpis.incentive(1000, 130, slabs, gate_ok=False)["gated"])

	def test_allocation_and_mileage(self):
		invoices = [
			{"name": "B", "due_date": date(2026, 2, 1), "outstanding": 100},
			{"name": "A", "due_date": date(2026, 1, 1), "outstanding": 50},
		]
		out, left = kpis.allocate(invoices, 120)
		self.assertEqual(out, [{"name": "A", "allocated": 50}, {"name": "B", "allocated": 70}])
		self.assertEqual(left, 0)
		self.assertEqual(kpis.allocate(invoices, 200)[1], 50)
		self.assertEqual(kpis.claim_km(40, 42), 42)
		self.assertEqual(kpis.claim_km(40, 60), 44)
		self.assertEqual(kpis.claim_km(40, None), 40)
		self.assertEqual(kpis.travel_amount(44, 0.5, 10, 3), 35)


if __name__ == "__main__":
	unittest.main()
