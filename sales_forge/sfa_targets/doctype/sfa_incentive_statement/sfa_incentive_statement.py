# Copyright (c) 2026, Usama Abdullah and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document

from sales_forge.utils.settings import today


class SFAIncentiveStatement(Document):
	def before_insert(self):
		self.month = frappe.utils.getdate(self.month).replace(day=1)

	@frappe.whitelist()
	def approve(self):
		from sales_forge.utils.roles import require_manager

		require_manager()
		if self.status != "Draft":
			frappe.throw(_("The statement is {0}.").format(_(self.status)))
		self.db_set({"status": "Approved", "approved_by": frappe.session.user})

	@frappe.whitelist()
	def mark_paid(self):
		from sales_forge.utils.roles import require_manager

		require_manager()
		if self.status != "Approved":
			frappe.throw(_("Approve the statement first."))
		self.db_set({"status": "Paid", "paid_on": today()})
