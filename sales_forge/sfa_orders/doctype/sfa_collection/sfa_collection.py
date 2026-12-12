# Copyright (c) 2026, Usama Abdullah and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import flt

from sales_forge.utils import erpnext, field
from sales_forge.utils.settings import setting_float


class SFACollection(Document):
	def validate(self):
		if flt(self.amount) <= 0:
			frappe.throw(_("The amount must be positive."))
		if not self.customer:
			self.customer = frappe.db.get_value("SFA Outlet", self.outlet, "customer")
		if not self.customer:
			frappe.throw(_("The outlet is not approved yet, so it has no customer account."))
		if self.mode != "Cash" and not self.reference_no:
			frappe.throw(_("Enter the cheque or transfer reference."))
		self.currency = self.currency or frappe.db.get_single_value("SalesForge Settings", "currency")
		if self.status != "Deposited":
			self.status = "Collected" if self.docstatus < 2 else self.status

	def before_submit(self):
		limit = setting_float("cash_limit", 0)
		if self.mode == "Cash" and limit and field.cash_in_hand(self.sales_rep) + flt(self.amount) > limit:
			frappe.throw(
				_("This would take your cash above the {0} you may hold; deposit cash first.").format(limit)
			)

	def on_submit(self):
		erpnext.make_payment_entry(self)
		field.refresh_cash(self.sales_rep)

	def on_cancel(self):
		if self.cash_deposit and frappe.db.get_value("SFA Cash Deposit", self.cash_deposit, "docstatus") == 1:
			frappe.throw(_("Cancel cash deposit {0} first.").format(self.cash_deposit))
		erpnext.cancel_payment_entry(self)
		field.refresh_cash(self.sales_rep)
