# Copyright (c) 2026, Usama Abdullah and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import flt

from sales_forge.utils import field


class SFADayLog(Document):
	def autoname(self):
		self.name = f"DAY-{self.sales_rep}-{frappe.utils.getdate(self.log_date)}"

	def validate(self):
		if self.start_odometer and self.end_odometer and flt(self.end_odometer) < flt(self.start_odometer):
			frappe.throw(_("The closing odometer is below the opening one."))
		self.currency = self.currency or frappe.db.get_single_value("SalesForge Settings", "currency")
		field.summarise_day(self)

	@frappe.whitelist()
	def recalculate(self):
		self.save()
