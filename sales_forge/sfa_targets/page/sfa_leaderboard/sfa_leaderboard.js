frappe.pages["sfa-leaderboard"].on_page_load = (wrapper) => {
	const page = frappe.ui.make_app_page({ parent: wrapper, title: __("Sales Leaderboard"), single_column: true });
	wrapper.board = new sales_forge.Leaderboard(page);
};

frappe.pages["sfa-leaderboard"].on_page_show = (wrapper) => wrapper.board && wrapper.board.load();

sales_forge.Leaderboard = class Leaderboard {
	constructor(page) {
		this.page = page;
		this.month = page.add_field({ fieldname: "month", label: __("Month"), fieldtype: "Date", default: frappe.datetime.month_start(), change: () => this.load() });
		page.set_primary_action(__("Refresh"), () => this.load(), "refresh");
		this.$root = $("<div></div>").appendTo(page.main);
	}

	load() {
		sales_forge.call("leaderboard", { month: this.month.get_value() }).then((d) => this.render(d));
	}

	render(d) {
		const e = sales_forge.e;
		const money = (v) => sales_forge.money(v, d.currency);
		const total = (f) => d.rows.reduce((a, r) => a + flt(r[f]), 0);
		const visits = total("visits");
		const productive = total("productive");
		this.$root.html(`
			<div class="sf-kpis">
				${sales_forge.kpi(__("Visits"), visits, "blue")}
				${sales_forge.kpi(__("Strike Rate"), visits ? `${flt((100 * productive) / visits, 1)}%` : "—", "green")}
				${sales_forge.kpi(__("Field Orders"), money(total("field_orders")), "green")}
				${sales_forge.kpi(__("Collections"), money(total("collections")), "blue")}
			</div>
			<div class="sf-panel">
				<table class="sf-table">
					<thead><tr><th></th><th>${__("Rep")}</th><th>${__("Territory")}</th><th>${__("Target Achievement")}</th><th class="num">${__("Revenue")}</th><th class="num">${__("Visits")}</th><th class="num">${__("Strike Rate")}</th><th class="num">${__("Lines / Call")}</th><th class="num">${__("Field Orders")}</th><th class="num">${__("Collections")}</th></tr></thead>
					<tbody>${d.rows
						.map((r, i) => {
							const a = r.achievement == null ? null : flt(r.achievement);
							return `<tr>
								<td class="sf-rank">${i + 1}</td>
								<td>${sales_forge.link("SFA Sales Rep", r.rep, r.rep_name)}</td>
								<td>${e(r.territory || "")}</td>
								<td style="min-width:150px">${a == null ? `<span class="sf-muted">${__("No target")}</span>` : `<b>${a}%</b><div class="sf-progress ${a >= 100 ? "green" : a < 70 ? "red" : "orange"}"><div style="width:${Math.min(100, a)}%"></div></div>`}</td>
								<td class="num">${r.revenue == null ? "—" : money(r.revenue)}</td>
								<td class="num">${r.visits}</td>
								<td class="num">${r.strike_rate == null ? "—" : r.strike_rate + "%"}</td>
								<td class="num">${r.lines_per_call == null ? "—" : r.lines_per_call}</td>
								<td class="num">${money(r.field_orders)}</td>
								<td class="num">${money(r.collections)}</td>
							</tr>`;
						})
						.join("")}</tbody>
				</table>
			</div>`);
	}
};
