frappe.pages["sfa-map"].on_page_load = (wrapper) => {
	const page = frappe.ui.make_app_page({ parent: wrapper, title: __("Field Map"), single_column: true });
	wrapper.map = new sales_forge.FieldMap(page);
};

frappe.pages["sfa-map"].on_page_show = (wrapper) => wrapper.map && wrapper.map.load();

sales_forge.FieldMap = class FieldMap {
	constructor(page) {
		this.page = page;
		this.day = page.add_field({ fieldname: "day", label: __("Day"), fieldtype: "Date", default: frappe.datetime.get_today(), change: () => this.load() });
		this.rep = page.add_field({ fieldname: "rep", label: __("Rep"), fieldtype: "Link", options: "SFA Sales Rep", change: () => this.load() });
		page.set_primary_action(__("Refresh"), () => this.load(), "refresh");
		this.$root = $(`<div>
			<div class="sf-legend" style="margin-bottom:8px">
				<span><i style="background:#16a34a"></i>${__("Visited in 7 days")}</span>
				<span><i style="background:#f59e0b"></i>${__("8-30 days")}</span>
				<span><i style="background:#dc2626"></i>${__("Over 30 days or never")}</span>
				<span><i style="background:#1d4ed8"></i>${__("Check-ins on the day")}</span>
			</div>
			<div class="sf-map"></div>
			<div class="sf-visits" style="margin-top:12px"></div>
		</div>`).appendTo(page.main);
	}

	load() {
		sales_forge.with_leaflet().then(() =>
			sales_forge.call("map_data", { day: this.day.get_value(), rep: this.rep.get_value() || null }).then((d) => this.render(d))
		);
	}

	render(d) {
		if (!this.map) {
			this.map = L.map(this.$root.find(".sf-map")[0]).setView([20, 0], 2);
			sales_forge.tiles().addTo(this.map);
		}
		if (this.layer) this.layer.remove();
		this.layer = L.layerGroup().addTo(this.map);
		const bounds = [];
		d.outlets.forEach((o) => {
			const color = o.days == null || o.days > 30 ? "#dc2626" : o.days > 7 ? "#f59e0b" : "#16a34a";
			L.circleMarker([o.latitude, o.longitude], { radius: 5, color, fillOpacity: 0.7, weight: 1 })
				.addTo(this.layer)
				.bindPopup(`<b>${sales_forge.e(o.outlet_name)}</b><br>${o.days == null ? __("Never visited") : __("{0} days since the last visit", [o.days])}${o.beat ? "<br>" + sales_forge.e(o.beat) : ""}`);
			bounds.push([o.latitude, o.longitude]);
		});
		const byRep = {};
		d.visits.forEach((v) => {
			if (!v.check_in_latitude) return;
			(byRep[v.sales_rep] = byRep[v.sales_rep] || []).push([v.check_in_latitude, v.check_in_longitude]);
			L.circleMarker([v.check_in_latitude, v.check_in_longitude], { radius: 7, color: "#1d4ed8", fillOpacity: 0.9 })
				.addTo(this.layer)
				.bindPopup(`<b>${sales_forge.e(v.rep_name)}</b><br>${sales_forge.e(v.outlet_name)}<br>${sales_forge.e(v.check_in_time.slice(11, 16))} · ${sales_forge.e(__(v.outcome || v.status))}`);
		});
		Object.values(byRep).forEach((line) => L.polyline(line, { color: "#1d4ed8", weight: 2, dashArray: "4 4" }).addTo(this.layer));
		if (bounds.length) this.map.fitBounds(L.latLngBounds(bounds), { padding: [20, 20] });
		this.$root.find(".sf-visits").html(
			sales_forge.table(
				[
					{ label: __("Time"), html: (v) => sales_forge.e(v.check_in_time.slice(11, 16)) },
					{ label: __("Rep"), field: "rep_name" },
					{ label: __("Outlet"), html: (v) => sales_forge.link("SFA Visit", v.name, v.outlet_name) },
					{ label: __("Outcome"), html: (v) => (v.outcome ? sales_forge.pill(v.outcome) : sales_forge.pill(v.status)) },
					{ label: __("Order"), num: 1, html: (v) => (v.order_value ? sales_forge.money(v.order_value) : "") },
					{ label: __("Fence"), html: (v) => (v.check_in_latitude ? sales_forge.pill(v.within_geofence ? "Inside" : "Outside") : "") },
				],
				d.visits,
				__("No visits on this day.")
			)
		);
	}
};
