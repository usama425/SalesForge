# Copyright (c) 2026, Usama Abdullah and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import flt


class SFAIncentivePlan(Document):
	def validate(self):
		self.currency = self.currency or frappe.db.get_single_value("SalesForge Settings", "currency")
		if flt(self.base_amount) <= 0:
			frappe.throw(_("The base amount must be positive."))
		if not any(
			flt(self.get(f))
			for f in ("weight_revenue", "weight_visits", "weight_new_outlets", "weight_collection")
		):
			frappe.throw(_("Give at least one KPI a weight."))
		points = [flt(s.min_achievement) for s in self.slabs]
		if len(points) != len(set(points)):
			frappe.throw(_("Two slabs start at the same achievement."))
		self.slabs.sort(key=lambda s: flt(s.min_achievement))
		for i, s in enumerate(self.slabs, start=1):
			s.idx = i
