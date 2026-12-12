frappe.ui.form.on("SFA Beat", {
	refresh(frm) {
		if (frm.is_new()) return;
		frm.add_custom_button(__("Optimise Route"), () =>
			frm.call("optimise_route").then((r) => {
				frappe.show_alert({ message: __("Route: {0} km", [flt(r.message, 1)]), indicator: "green" });
				frm.reload_doc();
			})
		).addClass("btn-primary");
		frm.add_custom_button(__("Add Outlets of the Territory"), () => {
			frappe.db.get_list("SFA Outlet", { filters: { territory: frm.doc.territory || undefined, status: ["!=", "Inactive"], beat: ["is", "not set"] }, fields: ["name", "outlet_name"], limit: 200 }).then((rows) => {
				const have = new Set((frm.doc.outlets || []).map((r) => r.outlet));
				rows.filter((r) => !have.has(r.name)).forEach((r) => frm.add_child("outlets", { outlet: r.name, outlet_name: r.outlet_name }));
				frm.refresh_field("outlets");
				frm.dirty();
			});
		}, __("Actions"));
		frm.add_custom_button(__("Journey Plans"), () => frappe.set_route("List", "SFA Journey Plan", { beat: frm.doc.name }), __("View"));
		sales_forge.route_map(frm.get_field("map_html").$wrapper, () => frm.call("route_points").then((r) => r.message));
	},
});

sales_forge.route_map = (wrap, load) => {
	wrap.html(`<div class="sf-map" style="height:320px"></div>`);
	const draw = (data) => {
		if (!data.points.length) {
			wrap.html(`<div class="sf-empty">${__("Give the outlets a location to see the route.")}</div>`);
			return;
		}
		const map = L.map(wrap.find(".sf-map")[0]);
		L.tileLayer(frappe.utils.map_defaults.tiles, frappe.utils.map_defaults.options).addTo(map);
		const line = [];
		if (data.start) {
			line.push(data.start);
			L.circleMarker(data.start, { radius: 7, color: "#111827" }).addTo(map).bindTooltip(__("Start"));
		}
		data.points.forEach((p) => {
			line.push([p.lat, p.lng]);
			L.marker([p.lat, p.lng]).addTo(map).bindTooltip(`${p.seq}. ${sales_forge.e(p.label || p.name)}`);
		});
		L.polyline(line, { color: "#c2410c", weight: 3 }).addTo(map);
		map.fitBounds(L.latLngBounds(line), { padding: [20, 20] });
	};
	sales_forge.with_leaflet().then(load).then(draw);
};
