# Copyright (c) 2026, Usama Abdullah and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document

from sales_forge.utils import planning


class SFAOutlet(Document):
	def validate(self):
		planning.validate_outlet(self)

	@frappe.whitelist()
	def approve(self):
		"""Make the ERPNext customer for a new outlet and set it active."""
		from sales_forge.utils.erpnext import make_customer
		from sales_forge.utils.roles import require_supervisor

		require_supervisor()
		if not self.customer:
			self.customer = make_customer(self)
		self.status = "Active"
		self.save()
		return self.customer

	@frappe.whitelist()
	def recalculate(self):
		planning.refresh_outlet(self.name)

	def on_trash(self):
		if frappe.db.exists("SFA Visit", {"outlet": self.name}):
			frappe.throw(_("The outlet has visits; set it inactive instead."))
