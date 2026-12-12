"""Install SalesForge: roles with read access to the ERPNext records field sales needs, custom fields,
outlet classes, no-order reasons and settings."""

import frappe
from frappe import _

from sales_forge.utils.roles import ROLES
from sales_forge.utils.settings import SETTINGS, clear_cache

CLASSES = [("A", "Weekly", 20), ("B", "Fortnightly", 15), ("C", "Monthly", 10)]
REASONS = [
	("Enough stock", 0),
	("Owner not available", 0),
	("Shop closed", 0),
	("Credit limit reached", 0),
	("Price too high", 0),
	("Collection only", 1),
]


def after_install():
	create_roles()
	sync_custom_fields()
	create_masters()
	setup_settings()
	frappe.db.commit()
	print(_("SalesForge installed. Open SalesForge Settings, then add reps, outlets and beats."))


def after_migrate():
	sync_custom_fields()


def sync_custom_fields():
	from sales_forge.utils.erpnext import sync_custom_fields as sync

	sync()


def before_uninstall():
	from sales_forge.utils.erpnext import get_custom_fields

	for doctype, fields in get_custom_fields().items():
		for field in fields:
			frappe.db.delete("Custom Field", {"dt": doctype, "fieldname": field["fieldname"]})


def before_tests():
	frappe.clear_cache()
	after_install()


def create_roles():
	for role, desk_access in ROLES:
		if not frappe.db.exists("Role", role):
			frappe.get_doc({"doctype": "Role", "role_name": role, "desk_access": desk_access}).insert(
				ignore_permissions=True
			)
	from sales_forge.utils.erpnext import grant_read_access

	grant_read_access([r for r, _desk in ROLES])
	clear_cache()


def create_masters():
	for name, frequency, minutes in CLASSES:
		if not frappe.db.exists("SFA Outlet Class", name):
			frappe.get_doc(
				{
					"doctype": "SFA Outlet Class",
					"class_name": name,
					"visit_frequency": frequency,
					"min_visit_minutes": minutes,
				}
			).insert(ignore_permissions=True)
	for reason, productive in REASONS:
		if not frappe.db.exists("SFA No Order Reason", reason):
			frappe.get_doc(
				{"doctype": "SFA No Order Reason", "reason": reason, "counts_as_productive": productive}
			).insert(ignore_permissions=True)


def setup_settings():
	settings = frappe.get_single(SETTINGS)
	if not settings.company:
		settings.company = frappe.defaults.get_global_default("company") or frappe.db.get_value("Company", {})
	if not settings.selling_price_list:
		settings.selling_price_list = frappe.db.get_single_value("Selling Settings", "selling_price_list")
	if not settings.customer_group:
		settings.customer_group = frappe.db.get_single_value("Selling Settings", "customer_group")
	if not settings.territory:
		settings.territory = frappe.db.get_single_value("Selling Settings", "territory")
	if settings.company and not settings.cash_account:
		settings.cash_account = frappe.get_cached_value("Company", settings.company, "default_cash_account")
	if settings.company and not settings.bank_account:
		settings.bank_account = frappe.get_cached_value("Company", settings.company, "default_bank_account")
	settings.flags.ignore_mandatory = True
	settings.flags.ignore_permissions = True
	settings.save()
	clear_cache()
