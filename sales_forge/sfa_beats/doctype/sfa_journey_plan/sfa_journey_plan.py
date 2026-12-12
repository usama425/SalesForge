# Copyright (c) 2026, Usama Abdullah and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document

from sales_forge.utils import planning


class SFAJourneyPlan(Document):
	def autoname(self):
		self.name = planning.plan_name(self.sales_rep, self.plan_date)

	def validate(self):
		seen = set()
		for i, row in enumerate(self.visits, start=1):
			if row.outlet in seen:
				frappe.throw(_("{0} is in the plan twice.").format(row.outlet_name or row.outlet))
			seen.add(row.outlet)
			row.sequence = i
		planning.refresh_plan(self)

	@frappe.whitelist()
	def skip(self, row: str, reason: str):
		for v in self.visits:
			if v.name == row and v.status == "Planned":
				v.status = "Skipped"
				v.skip_reason = reason
		self.save()
