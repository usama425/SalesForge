# Copyright (c) 2026, Usama Abdullah and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document

from sales_forge.utils import geo
from sales_forge.utils.roles import REP


class SFASalesRep(Document):
	def validate(self):
		if self.supervisor == self.name:
			frappe.throw(_("A rep cannot supervise themselves."))
		if (self.home_latitude or self.home_longitude) and not geo.valid(
			(self.home_latitude, self.home_longitude)
		):
			frappe.throw(_("The start point is not a valid location."))
		if self.van_sales and not self.van_warehouse:
			frappe.throw(_("Set the van warehouse."))

	def on_update(self):
		if self.is_active and REP not in frappe.get_roles(self.user):
			frappe.get_doc("User", self.user).add_roles(REP)
