# Copyright (c) 2026, Usama Abdullah and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import flt

from sales_forge.utils import field


class SFACashDeposit(Document):
	def validate(self):
		seen = set()
		for row in self.lines:
			if row.collection in seen:
				frappe.throw(_("Collection {0} is listed twice.").format(row.collection))
			seen.add(row.collection)
			c = frappe.db.get_value(
				"SFA Collection",
				row.collection,
				["sales_rep", "mode", "status", "docstatus", "amount"],
				as_dict=True,
			)
			if c.sales_rep != self.sales_rep or c.mode != "Cash" or c.docstatus != 1:
				frappe.throw(
					_("Row {0}: only submitted cash collections of {1} can be deposited.").format(
						row.idx, self.sales_rep
					)
				)
			if c.status != "Collected":
				frappe.throw(
					_("Row {0}: collection {1} is already {2}.").format(row.idx, row.collection, _(c.status))
				)
			row.amount = c.amount
		self.amount = sum(flt(r.amount) for r in self.lines)
		self.currency = self.currency or frappe.db.get_single_value("SalesForge Settings", "currency")

	def on_submit(self):
		for row in self.lines:
			frappe.db.set_value(
				"SFA Collection", row.collection, {"status": "Deposited", "cash_deposit": self.name}
			)
		field.refresh_cash(self.sales_rep)

	def on_cancel(self):
		for row in self.lines:
			frappe.db.set_value(
				"SFA Collection", row.collection, {"status": "Collected", "cash_deposit": None}
			)
		field.refresh_cash(self.sales_rep)

	@frappe.whitelist()
	def verify(self):
		from sales_forge.utils.roles import require_supervisor

		require_supervisor()
		if self.docstatus != 1:
			frappe.throw(_("Submit the deposit first."))
		self.db_set("verified_by", frappe.session.user)
		for row in self.lines:
			frappe.db.set_value("SFA Collection", row.collection, "status", "Verified")

	@frappe.whitelist()
	def fill_cash(self):
		"""Every cash collection of the rep that has not been deposited yet."""
		self.set("lines", [])
		for name in frappe.get_all(
			"SFA Collection",
			filters={"sales_rep": self.sales_rep, "mode": "Cash", "status": "Collected", "docstatus": 1},
			pluck="name",
			order_by="collection_date",
		):
			self.append("lines", {"collection": name})
		self.save()
