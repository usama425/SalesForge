"""SalesForge roles and the checks every endpoint makes."""

import frappe
from frappe import _

MANAGER = "SFA Manager"
SUPERVISOR = "SFA Supervisor"
REP = "SFA Sales Rep"
ANALYST = "SFA Analyst"
STAFF = (MANAGER, SUPERVISOR, REP)
OFFICE = (MANAGER, SUPERVISOR, ANALYST)

# (role, desk access)
ROLES = [(MANAGER, 1), (SUPERVISOR, 1), (REP, 1), (ANALYST, 1)]


def roles(user: str | None = None) -> set[str]:
	return set(frappe.get_roles(user or frappe.session.user))


def has_any(*wanted, user: str | None = None) -> bool:
	mine = roles(user)
	return "System Manager" in mine or bool(mine & set(wanted))


def is_manager(user: str | None = None) -> bool:
	return has_any(MANAGER, user=user)


def is_supervisor(user: str | None = None) -> bool:
	return has_any(MANAGER, SUPERVISOR, user=user)


def require(*wanted) -> None:
	if not has_any(*wanted):
		frappe.throw(
			_("You need one of these roles: {0}.").format(", ".join(_(r) for r in wanted)),
			frappe.PermissionError,
		)


def require_staff() -> None:
	require(*STAFF)


def require_supervisor() -> None:
	require(MANAGER, SUPERVISOR)


def require_manager() -> None:
	require(MANAGER)


def has_app_permission() -> bool:
	return has_any(*STAFF, ANALYST)
