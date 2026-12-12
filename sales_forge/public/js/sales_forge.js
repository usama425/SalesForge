frappe.provide("sales_forge");

// where the desk lives: /desk from Frappe v16, /app before
sales_forge.desk = "/desk";

sales_forge.COLORS = {
	Planned: "gray",
	"In Progress": "blue",
	Completed: "green",
	Open: "orange",
	Closed: "green",
	Visited: "green",
	Skipped: "red",
	Pending: "gray",
	Prospect: "blue",
	Active: "green",
	Inactive: "gray",
	Order: "green",
	"No Order": "orange",
	"Collection Only": "blue",
	Merchandising: "purple",
	Collected: "orange",
	Deposited: "green",
	Verified: "green",
	Draft: "gray",
	Approved: "green",
	Paid: "green",
	Rejected: "red",
	Submitted: "blue",
	Inside: "green",
	Outside: "red",
	A: "green",
	B: "blue",
	C: "orange",
};

sales_forge.e = (value) => frappe.utils.escape_html(value == null ? "" : String(value));

sales_forge.call = (method, args) => frappe.xcall(`sales_forge.api.${method}`, args || {});

sales_forge.num = (value, decimals = 3) => (value == null || value === "" ? "—" : format_number(value, null, decimals));

sales_forge.pct = (value, decimals = 1) => (value == null ? "—" : `${flt(value, decimals)}%`);

sales_forge.money = (value, currency) => format_currency(value || 0, currency || frappe.defaults.get_default("currency"));

sales_forge.pill = (text, color) =>
	`<span class="indicator-pill ${color || sales_forge.COLORS[text] || "gray"}">${sales_forge.e(__(text))}</span>`;

sales_forge.indicator = (status, field = "status") => [__(status), sales_forge.COLORS[status] || "gray", `${field},=,${status}`];

sales_forge.url = (doctype, name) => `${sales_forge.desk}/${frappe.router.slug(doctype)}${name ? "/" + encodeURIComponent(name) : ""}`;

sales_forge.link = (doctype, name, label) => `<a href="${sales_forge.url(doctype, name)}">${sales_forge.e(label || name)}</a>`;

sales_forge.kpi = (label, value, color, href) => `
	<a class="sf-kpi ${color || ""}" ${href ? `href="${href}"` : ""}>
		<div class="sf-kpi-value">${value}</div>
		<div class="sf-kpi-label">${sales_forge.e(label)}</div>
	</a>`;

sales_forge.table = (columns, rows, empty) => {
	if (!rows.length) return `<div class="sf-empty">${sales_forge.e(empty || __("Nothing here yet."))}</div>`;
	const head = columns.map((c) => `<th class="${c.num ? "num" : ""}">${sales_forge.e(c.label)}</th>`).join("");
	const body = rows
		.map((r) => `<tr>${columns.map((c) => `<td class="${c.num ? "num" : ""}">${c.html ? c.html(r) : sales_forge.e(r[c.field])}</td>`).join("")}</tr>`)
		.join("");
	return `<table class="sf-table"><thead><tr>${head}</tr></thead><tbody>${body}</tbody></table>`;
};

// Leaflet is global on v14/v15 desks and loaded on demand from v16
sales_forge.with_leaflet = () =>
	window.L ? Promise.resolve() : new Promise((resolve) => frappe.require(["leaflet.bundle.js", "leaflet.bundle.css"], resolve));

// map tiles: frappe.utils.map_defaults is {tiles: url, options} up to v15 and {tiles: {default_tile}} from v16
sales_forge.tiles = () => {
	const d = frappe.utils.map_defaults || {};
	if (d.tiles && d.tiles.default_tile) return L.tileLayer(d.tiles.default_tile.url, d.tiles.default_tile.options);
	return L.tileLayer(typeof d.tiles === "string" ? d.tiles : "https://tile.openstreetmap.org/{z}/{x}/{y}.png", d.options || { attribution: "&copy; OpenStreetMap contributors" });
};
