# Copyright (c) 2026, Usama Abdullah and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document

from sales_forge.utils import targets


class SFATravelClaim(Document):
	def validate(self):
		self.month = targets.month_bounds(self.month)[0]
		self.currency = self.currency or frappe.db.get_single_value("SalesForge Settings", "currency")
		if self.is_new() and not self.days:
			targets.fill_claim(self)
		other = frappe.db.get_value(
			"SFA Travel Claim",
			{
				"sales_rep": self.sales_rep,
				"month": self.month,
				"docstatus": ["<", 2],
				"name": ["!=", self.name],
			},
		)
		if other:
			frappe.throw(_("{0} already has travel claim {1} for this month.").format(self.sales_rep, other))
		targets.total_claim(self)

	def before_submit(self):
		self.approved_by = frappe.session.user

	def on_submit(self):
		targets.link_days(self)

	def on_cancel(self):
		targets.link_days(self, cancel=True)

	@frappe.whitelist()
	def refresh_days(self):
		targets.fill_claim(self)
		self.save()
