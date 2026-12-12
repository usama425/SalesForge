# Copyright (c) 2026, Usama Abdullah and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import flt, getdate

from sales_forge.utils.scheme_ops import lines_of


class SFAScheme(Document):
	def validate(self):
		if getdate(self.valid_to) < getdate(self.valid_from):
			frappe.throw(_("The scheme ends before it starts."))
		self.currency = self.currency or frappe.db.get_single_value("SalesForge Settings", "currency")
		for item in lines_of(self.items):
			if not frappe.db.exists("Item", item):
				frappe.throw(_("Item {0} does not exist.").format(item))
		for group in lines_of(self.item_groups):
			if not frappe.db.exists("Item Group", group):
				frappe.throw(_("Item group {0} does not exist.").format(group))
		for row in self.slabs:
			if self.scheme_type == "Free Item" and (
				flt(row.min_qty) <= 0 or not row.free_item or flt(row.free_qty) <= 0
			):
				frappe.throw(
					_("Slab {0}: give the quantity to buy, the free item and how many are free.").format(
						row.idx
					)
				)
			if self.scheme_type == "Quantity Slab" and (
				flt(row.min_qty) <= 0 or not 0 < flt(row.discount_pct) <= 100
			):
				frappe.throw(
					_("Slab {0}: give the quantity and a discount between 0 and 100.").format(row.idx)
				)
			if self.scheme_type == "Value Slab" and (
				flt(row.min_amount) <= 0 or not 0 < flt(row.discount_pct) <= 100
			):
				frappe.throw(
					_("Slab {0}: give the order value and a discount between 0 and 100.").format(row.idx)
				)
