app_name = "sales_forge"
app_title = "SalesForge"
app_publisher = "Usama Abdullah"
app_description = "Field sales on ERPNext: outlets, beats and journey plans, a mobile field app with GPS check-in, orders with schemes, collections, targets and incentives, mileage and travel claims"
app_email = "uabdullah425@gmail.com"
app_license = "MIT"
required_apps = ["frappe", "erpnext"]

add_to_apps_screen = [
	{
		"name": "sales_forge",
		"logo": "/assets/sales_forge/images/salesforge-logo.svg",
		"title": "SalesForge",
		"route": "/desk/salesforge",
		"has_permission": "sales_forge.utils.roles.has_app_permission",
	}
]

# Assets
app_include_css = "/assets/sales_forge/css/sales_forge.css"
app_include_js = "/assets/sales_forge/js/sales_forge.js"

# Installation
after_install = "sales_forge.install.after_install"
after_migrate = "sales_forge.install.after_migrate"
before_uninstall = "sales_forge.install.before_uninstall"
before_tests = "sales_forge.install.before_tests"

scheduler_events = {
	# journey plans for the week ahead, stale visits, targets and outlet activity
	"daily": ["sales_forge.tasks.daily"],
}
