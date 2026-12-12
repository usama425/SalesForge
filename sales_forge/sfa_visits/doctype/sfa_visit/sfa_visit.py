# Copyright (c) 2026, Usama Abdullah and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document

from sales_forge.utils import field


class SFAVisit(Document):
	def validate(self):
		if self.outcome == "No Order" and self.status == "Completed" and not self.no_order_reason:
			frappe.throw(_("Pick the reason there was no order."))
		self.duration_minutes = field.duration(self)
		self.currency = self.currency or frappe.db.get_single_value("SalesForge Settings", "currency")

	def on_trash(self):
		if self.sales_order or self.sales_invoice or self.collection:
			frappe.throw(_("The visit has an order or a collection and cannot be deleted."))
