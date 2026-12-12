# Copyright (c) 2026, Usama Abdullah and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document

from sales_forge.utils import targets


class SFATarget(Document):
	def before_insert(self):
		self.month = targets.month_bounds(self.month)[0]

	def validate(self):
		self.month = targets.month_bounds(self.month)[0]
		self.currency = self.currency or frappe.db.get_single_value("SalesForge Settings", "currency")
		groups = [r.item_group for r in self.item_groups]
		if len(groups) != len(set(groups)):
			frappe.throw(_("An item group is listed twice."))
		targets.compute_target(self)

	@frappe.whitelist()
	def make_incentive_statement(self):
		from sales_forge.utils.roles import require_supervisor

		require_supervisor()
		return targets.make_statement(self.name)
