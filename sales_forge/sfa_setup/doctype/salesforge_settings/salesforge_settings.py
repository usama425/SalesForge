# Copyright (c) 2026, Usama Abdullah and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import cint, flt


class SalesForgeSettings(Document):
	def validate(self):
		if cint(self.geofence_metres) <= 0:
			self.geofence_metres = 150
		if flt(self.cash_limit) < 0:
			frappe.throw(_("The cash limit cannot be negative."))
		for field in ("cash_account", "bank_account"):
			account = self.get(field)
			if (
				account
				and self.company
				and frappe.db.get_value("Account", account, "company") != self.company
			):
				frappe.throw(_("{0} belongs to another company.").format(account))

	def on_update(self):
		from sales_forge.utils.settings import clear_cache

		clear_cache()
