frappe.pages["sfa-field"].on_page_load = (wrapper) => {
	const page = frappe.ui.make_app_page({ parent: wrapper, title: __("Field App"), single_column: true });
	wrapper.app = new sales_forge.FieldApp(page);
};

frappe.pages["sfa-field"].on_page_show = (wrapper) => wrapper.app && wrapper.app.home();

// A phone-sized field app: the day, the stops, check-in, order, collect, check-out.
sales_forge.FieldApp = class FieldApp {
	constructor(page) {
		this.page = page;
		this.$root = $(`<div class="sf-field"></div>`).appendTo(page.main);
		page.set_secondary_action(__("Refresh"), () => this.home());
	}

	where() {
		return new Promise((resolve) => {
			if (!navigator.geolocation) return resolve({});
			navigator.geolocation.getCurrentPosition(
				(p) => resolve({ lat: p.coords.latitude, lng: p.coords.longitude }),
				() => resolve({}),
				{ enableHighAccuracy: true, timeout: 12000, maximumAge: 30000 }
			);
		});
	}

	call(method, args, freeze = true) {
		return frappe.call({ method: `sales_forge.api.${method}`, args: args || {}, freeze }).then((r) => r.message);
	}

	home() {
		this.call("field_today", {}, false).then((d) => {
			this.data = d;
			if (d.open_visit) return this.visit_screen(d.open_visit);
			this.render_home();
		});
	}

	render_home() {
		const d = this.data;
		const e = sales_forge.e;
		const stops = d.stops
			.map(
				(s, i) => `<div class="sf-stop ${s.status !== "Planned" ? "done" : ""}">
					<div><span class="sf-seq">${i + 1}</span><b>${e(s.outlet_name)}</b>
						<div class="sf-muted small" style="margin-left:34px">${s.last_visit ? __("Last visit {0}", [frappe.datetime.prettyDate(s.last_visit)]) : __("Never visited")}${s.approved ? "" : " · " + __("not approved")}</div></div>
					<div>${
						s.status === "Planned"
							? `<button class="btn btn-sm btn-primary sf-in" data-outlet="${e(s.outlet)}" ${d.day.started && !d.day.closed ? "" : "disabled"}>${__("Check In")}</button>
							   <button class="btn btn-sm btn-default sf-skip" data-row="${e(s.row)}">${__("Skip")}</button>`
							: sales_forge.pill(s.status)
					}</div>
				</div>`
			)
			.join("");
		this.$root.html(`
			<div class="sf-card">
				<h4>${e(d.rep.rep_name)}</h4>
				<div class="sf-muted">${frappe.datetime.str_to_user(frappe.datetime.get_today())} · ${__("Cash in hand")}: ${sales_forge.money(d.rep.cash_in_hand)}</div>
				${!d.day.started ? `<button class="btn btn-primary btn-lg sf-start">${__("Start My Day")}</button>` : d.day.closed ? `<p class="sf-muted" style="margin-top:8px">${__("Your day is closed.")}</p>` : `<button class="btn btn-default btn-lg sf-end">${__("End My Day")}</button>`}
			</div>
			<div class="sf-card">
				<h4>${__("Today's outlets")}</h4>
				${stops || `<div class="sf-empty">${__("No journey plan for today.")}</div>`}
				<button class="btn btn-default btn-lg sf-other" ${d.day.started && !d.day.closed ? "" : "disabled"}>${__("Visit Another Outlet")}</button>
				<button class="btn btn-default btn-lg sf-new">${__("Add a New Outlet")}</button>
			</div>`);
		this.$root.find(".sf-start").on("click", () => this.day_action("start_day"));
		this.$root.find(".sf-end").on("click", () => this.day_action("end_day"));
		this.$root.find(".sf-in").on("click", (ev) => this.check_in($(ev.currentTarget).data("outlet")));
		this.$root.find(".sf-skip").on("click", (ev) =>
			frappe.prompt({ fieldname: "reason", fieldtype: "Data", label: __("Why skip?"), reqd: 1 }, (v) =>
				this.call("skip_stop", { plan: d.plan, row: $(ev.currentTarget).data("row"), reason: v.reason }).then(() => this.home())
			)
		);
		this.$root.find(".sf-other").on("click", () => this.other_outlet());
		this.$root.find(".sf-new").on("click", () => this.new_outlet());
	}

	day_action(method) {
		frappe.prompt(
			{ fieldname: "odometer", fieldtype: "Float", label: __("Odometer (optional)") },
			(v) =>
				this.where().then((p) =>
					this.call(method, { ...p, odometer: v.odometer }).then((r) => {
						if (method === "end_day") frappe.msgprint(__("Day closed: {0} visits, {1} with orders, {2} km.", [r.visits, r.productive, r.km]));
						this.home();
					})
				),
			method === "start_day" ? __("Start My Day") : __("End My Day")
		);
	}

	check_in(outlet) {
		this.where().then((p) =>
			this.call("check_in", { outlet, ...p }).then((r) => {
				if (!r.within_geofence && r.distance) frappe.show_alert({ message: __("You are {0} m from the outlet.", [Math.round(r.distance)]), indicator: "orange" });
				this.home();
			})
		);
	}

	other_outlet() {
		this.where().then((p) =>
			this.call("nearby_outlets", p, false).then((rows) => {
				const d = new frappe.ui.Dialog({ title: __("Outlets near you"), fields: [{ fieldtype: "HTML", fieldname: "list" }] });
				d.fields_dict.list.$wrapper.html(
					rows
						.map((r) => `<div class="sf-stop"><div><b>${sales_forge.e(r.outlet_name)}</b><div class="sf-muted small">${r.km == null ? "" : r.km + " km"}</div></div><button class="btn btn-sm btn-primary" data-o="${sales_forge.e(r.name)}">${__("Check In")}</button></div>`)
						.join("") || `<div class="sf-empty">${__("No outlets found.")}</div>`
				);
				d.fields_dict.list.$wrapper.find("button").on("click", (ev) => {
					d.hide();
					this.check_in($(ev.currentTarget).data("o"));
				});
				d.show();
			})
		);
	}

	new_outlet() {
		frappe.prompt(
			[
				{ fieldname: "outlet_name", fieldtype: "Data", label: __("Outlet name"), reqd: 1 },
				{ fieldname: "channel", fieldtype: "Select", label: __("Channel"), options: "Retail\nWholesale\nSupermarket\nPharmacy\nHoReCa\nInstitution\nOther", default: "Retail" },
				{ fieldname: "owner_name", fieldtype: "Data", label: __("Owner or contact") },
				{ fieldname: "phone", fieldtype: "Data", label: __("Phone") },
			],
			(v) => this.where().then((p) => this.call("add_outlet", { ...v, ...p }).then(() => frappe.show_alert({ message: __("Outlet sent for approval"), indicator: "green" }))),
			__("New Outlet")
		);
	}

	visit_screen(v) {
		const e = sales_forge.e;
		const fence = v.gps_missing
			? `<span class="sf-fail">${__("No GPS fix")}</span>`
			: v.within_geofence
				? sales_forge.pill("Inside")
				: `${sales_forge.pill("Outside")} ${__("{0} m away", [Math.round(v.distance_from_outlet || 0)])}`;
		const ordered = v.sales_order || v.sales_invoice;
		this.$root.html(`
			<div class="sf-card">
				<h4>${e(v.outlet_name)}</h4>
				<div>${fence}</div>
				${ordered ? `<p style="margin-top:8px">${__("Order {0}: {1}", [e(ordered), sales_forge.money(v.order_value)])}</p>` : ""}
				${v.collected_amount ? `<p>${__("Collected {0}", [sales_forge.money(v.collected_amount)])}</p>` : ""}
				${ordered ? "" : `<button class="btn btn-primary btn-lg sf-order">${__("Take Order")}</button>`}
				<button class="btn btn-default btn-lg sf-collect">${__("Collect Payment")}</button>
				<button class="btn btn-default btn-lg sf-out">${__("Check Out")}</button>
			</div>`);
		this.$root.find(".sf-order").on("click", () => this.order_screen(v));
		this.$root.find(".sf-collect").on("click", () =>
			frappe.prompt(
				[
					{ fieldname: "amount", fieldtype: "Currency", label: __("Amount"), reqd: 1 },
					{ fieldname: "mode", fieldtype: "Select", label: __("Paid by"), options: "Cash\nCheque\nBank Transfer", default: "Cash" },
					{ fieldname: "reference_no", fieldtype: "Data", label: __("Cheque / transfer reference"), depends_on: "eval:doc.mode!='Cash'" },
				],
				(a) => this.call("collect", { visit: v.name, ...a }).then(() => this.home()),
				__("Collect Payment")
			)
		);
		this.$root.find(".sf-out").on("click", () => {
			const fields = ordered
				? [{ fieldname: "notes", fieldtype: "Small Text", label: __("Notes") }]
				: [
						{ fieldname: "outcome", fieldtype: "Select", label: __("Outcome"), options: "No Order\nCollection Only\nMerchandising", default: v.collected_amount ? "Collection Only" : "No Order", reqd: 1 },
						{ fieldname: "reason", fieldtype: "Select", label: __("Reason"), options: ["", ...this.data.reasons].join("\n"), depends_on: "eval:doc.outcome=='No Order'" },
						{ fieldname: "notes", fieldtype: "Small Text", label: __("Notes") },
					];
			frappe.prompt(fields, (o) => this.where().then((p) => this.call("check_out", { visit: v.name, ...o, ...p }).then(() => this.home())), __("Check Out"));
		});
	}

	order_screen(v) {
		const e = sales_forge.e;
		this.lines = {};
		this.$root.html(`
			<div class="sf-card">
				<h4>${__("Order for {0}", [e(v.outlet_name)])}</h4>
				<input class="form-control sf-search" placeholder="${__("Search items")}">
				<div class="sf-items" style="margin-top:8px"></div>
			</div>
			<div class="sf-card sf-summary"><div class="sf-muted">${__("Enter quantities to see the price with schemes.")}</div></div>
			<div class="sf-card">
				<button class="btn btn-primary btn-lg sf-place" disabled>${__("Place Order")}</button>
				<button class="btn btn-default btn-lg sf-back">${__("Back")}</button>
			</div>`);
		const load = (search) =>
			this.call("catalog", { outlet: v.outlet, search }, false).then((items) => {
				this.$root.find(".sf-items").html(
					items
						.map(
							(i) => `<div class="sf-line"><div><b>${e(i.item_name)}</b><div class="sf-muted small">${sales_forge.money(i.rate)} · ${__("stock")} ${flt(i.stock)}</div></div>
							<input type="number" min="0" class="form-control input-sm sf-qty" data-item="${e(i.name)}" value="${this.lines[i.name] || ""}"><div class="num sf-amt" data-item="${e(i.name)}"></div></div>`
						)
						.join("") || `<div class="sf-empty">${__("No priced items found.")}</div>`
				);
				this.$root.find(".sf-qty").on("change", (ev) => {
					const q = flt(ev.currentTarget.value);
					const item = $(ev.currentTarget).data("item");
					if (q > 0) this.lines[item] = q;
					else delete this.lines[item];
					this.preview(v);
				});
			});
		load();
		let timer;
		this.$root.find(".sf-search").on("input", (ev) => {
			clearTimeout(timer);
			timer = setTimeout(() => load(ev.currentTarget.value), 300);
		});
		this.$root.find(".sf-back").on("click", () => this.visit_screen(v));
		this.$root.find(".sf-place").on("click", () =>
			frappe.confirm(__("Place this order?"), () =>
				this.call("place_order", { visit: v.name, lines: this.payload() }).then((r) => {
					frappe.show_alert({ message: __("{0} {1} placed", [__(r.doctype), r.name]), indicator: "green" });
					this.home();
				})
			)
		);
	}

	payload() {
		return Object.entries(this.lines).map(([item_code, qty]) => ({ item_code, qty }));
	}

	preview(v) {
		const lines = this.payload();
		const $s = this.$root.find(".sf-summary");
		this.$root.find(".sf-place").prop("disabled", !lines.length);
		if (!lines.length) return $s.html(`<div class="sf-muted">${__("No items yet.")}</div>`);
		this.call("preview_order", { visit: v.name, lines }, false).then((r) => {
			r.lines.forEach((l) => this.$root.find(`.sf-amt[data-item="${l.item_code}"]`).html(`${sales_forge.money(l.amount)}${l.discount_pct ? `<div class="sf-free">-${flt(l.discount_pct, 1)}%</div>` : ""}`));
			const free = r.free.map((f) => `<div class="sf-free">+ ${flt(f.qty)} × ${sales_forge.e(f.item_code)} ${__("free")} (${sales_forge.e(f.scheme)})</div>`).join("");
			$s.html(`${free}${r.order_scheme ? `<div class="sf-free">${__("{0}: {1}% off the order", [sales_forge.e(r.order_scheme), r.order_discount_pct])}</div>` : ""}
				<div class="sf-muted">${__("Before discounts")}: ${sales_forge.money(r.gross)} · ${__("Discount")}: ${sales_forge.money(r.discount)}</div>
				<div class="sf-total">${sales_forge.money(r.net)}</div>`);
		});
	}
};
