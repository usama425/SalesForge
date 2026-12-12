# Copyright (c) 2026, Usama Abdullah and contributors
# For license information, please see license.txt

import frappe
from frappe.model.document import Document

from sales_forge.utils import planning


class SFABeat(Document):
	def validate(self):
		planning.validate_beat(self)

	def on_update(self):
		planning.link_outlets(self)

	def on_trash(self):
		frappe.db.sql("update `tabSFA Outlet` set beat = null where beat = %s", self.name)

	@frappe.whitelist()
	def optimise_route(self):
		from sales_forge.utils.roles import require_supervisor

		require_supervisor()
		return planning.optimise(self)

	@frappe.whitelist()
	def route_points(self):
		start = planning.start_point(self)
		points = []
		for row, outlet in planning.outlet_points(self):
			p = planning.point(outlet) if outlet else None
			if p:
				points.append(
					{"seq": row.idx, "name": row.outlet, "label": row.outlet_name, "lat": p[0], "lng": p[1]}
				)
		return {"start": start, "points": points}
