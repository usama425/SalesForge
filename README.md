<div align="center">

<img src="sales_forge/public/images/salesforge-logo.svg" width="72" alt="SalesForge logo">

# SalesForge

**Field sales and beat planning on ERPNext**

Outlets & Geo-fences · Beats with Optimised Routes · Journey Plans · Mobile Field App with GPS Check-in · Orders & Van Sales with Schemes · Collections into Payment Entries · Cash Deposits · Targets & Incentives · GPS Mileage & Travel Claims · Field Map & Leaderboard

![Frappe](https://img.shields.io/badge/Frappe-v14%20%7C%20v15%20%7C%20v16-0089FF?logo=frappe&logoColor=white)
![ERPNext](https://img.shields.io/badge/ERPNext-required-2F9E44)
![Python](https://img.shields.io/badge/Python-3.10%2B-3776AB?logo=python&logoColor=white)
![License](https://img.shields.io/badge/License-MIT-yellow)

</div>

---

SalesForge runs a field sales team on top of ERPNext.

- **Planning**:
  - Outlets (shops, pharmacies, wholesalers) are placed on the map with a geo-fence and grouped into **beats**.
  - A beat is reordered into the shortest route and runs weekly, fortnightly or monthly.
  - Every night, beats become **journey plans** for the week ahead.
- **In the field**, reps work from a phone-sized **Field App**:
  - start the day, check in at each outlet (GPS checked against the geo-fence)
  - take an order priced by the active **schemes**
  - collect a payment, check out with an outcome
- **In ERPNext**:
  - orders become Sales Orders, or stock-updating Sales Invoices for van sales
  - collections become Payment Entries allocated to the oldest invoices
  - cash is tracked until it is deposited
- **For managers**:
  - **monthly targets** (revenue, visits, new outlets, collections, item groups)
  - **incentive plans** with weights, slabs, accelerators, caps and a strike-rate gate
  - **day logs** with GPS mileage that end in **travel claims**
  - a live **Field Map** and a **Leaderboard**

## Table of contents

- [Features](#features)
- [Modules and DocTypes](#modules-and-doctypes)
- [Installation](#installation)
- [Getting started](#getting-started)
- [Routes and journey plans](#routes-and-journey-plans)
- [The field app](#the-field-app)
- [Schemes](#schemes)
- [Orders, collections and cash](#orders-collections-and-cash)
- [Targets and incentives](#targets-and-incentives)
- [Mileage and travel claims](#mileage-and-travel-claims)
- [Roles](#roles)
- [Reports, pages and print formats](#reports-pages-and-print-formats)
- [Automation](#automation)
- [Demo data](#demo-data)
- [Running tests](#running-tests)
- [Project structure](#project-structure)
- [License](#license)

## Features

### Planning
- **Reps** linked to a user, an ERPNext Sales Person (for the sales team on every order), a supervisor, a territory, a start point and, for van sales, a van warehouse.
- **Outlets**:
  - channel (retail, wholesale, supermarket, pharmacy, HoReCa…), class (A/B/C with a visit frequency each), territory, contact
  - location and geo-fence radius
  - activity: last visit, last order, visits and orders this month, average order
- **New outlets** are captured in the field as prospects with their GPS position. A supervisor **approves** them, which creates the ERPNext Customer.
- **Beats**:
  - an ordered list of outlets with the km between stops, the route length and the estimated time
  - an outlet can only be on one active beat
  - *Optimise Route* reorders the outlets (nearest neighbour, then 2-opt), and the route is drawn on a map
- **Journey plans** per rep and day are made from the beat schedules. Each stop is *Planned*, *Visited* or *Skipped* with a reason. Unplanned visits are added, and coverage is worked out.

### In the field
- **Day start and end** with GPS position and odometer.
- **Check-in** records the GPS position, the distance from the outlet and whether it is inside the geo-fence:
  - a missing fix is flagged
  - the first GPS check-in at an outlet without a location places it on the map
  - orders can be refused outside the fence
- **Orders** are priced live with schemes, and the rep sees the discounts and free goods before placing them.
- **Collections** in cash, by cheque or by transfer, within a cash limit.
- **Check-out** with an outcome (*Order*, *No Order* with a reason, *Collection Only*, *Merchandising*), notes, photos and a shelf audit (facings, stock, price seen, out of stock, competitor).

### Money
- **Field orders**: Sales Orders (draft or submitted, as you choose), or Sales Invoices with *Update Stock* from the van warehouse for van sales. Each order:
  - names the rep, the visit and the schemes applied
  - has the rep's sales person in the sales team
  - uses the customer's price list and the default sales taxes
- **Collections**:
  - a *Receive* Payment Entry from the customer, allocated to their oldest open invoices; the rest stays as an advance
  - a printable receipt for the outlet
- **Cash deposits** hand a rep's cash over. A supervisor verifies them, and the rep's cash in hand is always shown.

### Targets and pay
- **Monthly targets per rep** for:
  - revenue: invoices, or submitted orders, where the rep is on the document or their sales person is in the sales team
  - visits, new outlets onboarded and collections
  - item-group quantities and amounts
- **Achievement**: weighted achievement and strike rate.
- **Incentive plans** with KPI weights, payout slabs, an accelerator above 100%, a cap and a minimum strike rate below which nothing is paid. **Incentive statements** are approved and marked paid.
- **Travel claims** per month from the closed day logs: mileage at the rep's or company rate, a daily allowance when the rep made enough visits, and other expenses.

## Modules and DocTypes

24 DocTypes in 5 modules. They are all prefixed **SFA**, because ERPNext already has *Sales Person*, *Territory*, *Campaign* and so on.

| Module | DocTypes |
|---|---|
| **SFA Setup** | SalesForge Settings, SFA Sales Rep, SFA Outlet Class, SFA No Order Reason |
| **SFA Beats** | SFA Outlet, SFA Beat (+ Beat Outlet), SFA Journey Plan (+ Visit) |
| **SFA Visits** | SFA Visit (+ Shelf Audit), SFA Day Log |
| **SFA Orders** | SFA Scheme (+ Slab), SFA Collection (submittable), SFA Cash Deposit (submittable, + Line) |
| **SFA Targets** | SFA Target (+ Item Group), SFA Incentive Plan (+ Slab), SFA Incentive Statement, SFA Travel Claim (submittable, + Day) |

## Installation

SalesForge needs ERPNext. Use the branch that matches your bench:

| Branch | Frappe / ERPNext | Python |
|---|---|---|
| [`version-16`](https://github.com/usama425/SalesForge/tree/version-16) | v16 | 3.14 |
| [`version-15`](https://github.com/usama425/SalesForge/tree/version-15) | v15 | 3.10 or newer |
| [`version-14`](https://github.com/usama425/SalesForge/tree/version-14) | v14 | 3.10 or newer |

```bash
cd ~/frappe-bench
bench get-app erpnext --branch version-16     # if it is not installed yet
bench get-app https://github.com/usama425/SalesForge --branch version-16   # or version-15 / version-14

bench --site your-site.local install-app erpnext sales_forge
bench --site your-site.local migrate
```

On install, SalesForge adds:
- **Roles**: SFA Manager, SFA Supervisor, SFA Sales Rep and SFA Analyst. They get read access to the ERPNext records orders and payments need (items, prices, customers, accounts, tax templates…).
- **Outlet classes**: A (weekly), B (fortnightly) and C (monthly).
- **No-order reasons**: *Collection only* counts as a productive call.
- **Custom fields**:
  - *Field Sales Rep*, *Field Visit* and *Schemes Applied* on Sales Order and Sales Invoice
  - *Field Collection* on Payment Entry
  - *Field Outlet* on Customer
- **Settings** filled from your company and Selling Settings: price list, customer group, territory, cash and bank accounts.

There are no other dependencies. Maps use the Leaflet library that ships with Frappe.

## Getting started

1. Check **SalesForge Settings**: company, price list, warehouse, whether field orders are submitted, the geo-fence, the cash and bank accounts, the cash limit, the mileage rate and the daily allowance.
2. Create a **Sales Rep** for each field user. Set their start point and, for van sales, the van warehouse.
3. Add **outlets** with their location (or let reps capture them in the field) and approve them.
4. Build **beats**, press *Optimise Route*, and set the weekday and frequency.
5. Reps open the **Field App** on their phone each morning. Supervisors watch the **Field Map** and the **Leaderboard**.

## Routes and journey plans

- **Distances** are great-circle distances (haversine) between outlet coordinates, starting from the rep's start point.
- **Optimise Route** first builds a nearest-neighbour route, then improves it with 2-opt (reversing segments while that makes the route shorter). Outlets without a location keep their place at the end.
- **Estimated time** assumes 25 km/h plus each outlet class's expected visit length.

| Frequency | Runs on |
|---|---|
| Weekly | every chosen weekday |
| Fortnightly | the chosen weekday every other week, counted from an anchor date |
| Monthly | the n-th chosen weekday of the month (1 to 4) |

The nightly job makes plans for the next 7 days. Plans that have started are never rebuilt.

## The field app

The **Field App** page is built for a phone:

| Screen | What the rep can do |
|---|---|
| Today | start or end the day (with an optional odometer reading), see today's outlets with the last visit, check in, skip with a reason, visit an outlet nearby, add a new outlet |
| Visit | see whether they are inside the geo-fence, take an order, collect a payment, check out |
| Order | search priced items with stock in their warehouse, enter quantities, see the scheme discounts, free goods and total, place the order |

GPS comes from the browser. Without a fix, the visit is recorded and flagged.

## Schemes

| Type | Rule |
|---|---|
| Free Item | buy N (of the line), get M of an item free; repeats for each multiple |
| Quantity Slab | the highest quantity slab the line reaches gives its discount |
| Value Slab | the order value after line discounts gives a discount on every line (discounts compound) |

How schemes are chosen and limited:
- **Scope**: each scheme can be limited to items, item groups, channels and outlet classes, and to dates.
- **Best scheme per line**: for each line, the scheme worth the most wins.
- **Budget**: a scheme can have a budget, and it stops once the discounts and free goods given reach it.

On the ERPNext order, scheme prices replace pricing rules (*Ignore Pricing Rule* is set). Free goods are separate rows marked *Is Free Item* at a rate of zero.

## Orders, collections and cash

- **Orders** need an approved outlet (with a customer). By default they must be taken inside the geo-fence.
- **Collection allocation** goes oldest due date first. Whatever is not allocated stays on the Payment Entry as an advance.
- **Payment Entries** are drafts unless *Submit Payment Entries* is on. Cancelling a collection deletes its draft entry; a posted one must be cancelled first.
- **Cash** stays *Collected* until it is in a submitted **Cash Deposit**, then becomes *Deposited*, and *Verified* once a supervisor checks it. Above the cash limit, a rep must deposit before collecting more cash.

## Targets and incentives

| Measure | Source |
|---|---|
| Revenue | net total of submitted Sales Invoices (or Sales Orders) dated in the month, where the document names the rep or the rep's sales person is in the sales team |
| Visits / strike rate / lines | completed visits, visits with an order, order lines |
| New outlets | outlets the rep onboarded that were approved in the month |
| Collections | submitted collections |
| Item groups | quantity and net amount of invoice (or order) items in each group |

**Weighted achievement** is the average of the KPI achievements by the plan's weights, each capped at 150%.

**Payout percentage**:
1. Take the highest slab reached.
2. Add the accelerator × (achievement − 100) when above 100%.
3. Limit it to the cap.

The incentive is base × payout %, or nothing if the strike rate is below the gate.

## Mileage and travel claims

- **GPS distance**: each day log adds up the distances between the day's start, every check-in in time order, and the day's end. A jump faster than 150 km/h is treated as a bad GPS fix and skipped.
- **Claimed kilometres**: the odometer distance, but never more than the GPS distance plus the tolerance (10% by default).
- **Travel claims** list each closed day of the month, with mileage at the rate, the daily allowance when the rep made the minimum visits, and any other expenses. Supervisors approve claims by submitting them, and a rep can have only one claim a month.

## Roles

| Role | Can |
|---|---|
| SFA Manager | everything: settings, incentive plans, approving statements |
| SFA Supervisor | reps, beats, plans, approving outlets, verifying deposits, approving travel claims, targets |
| SFA Sales Rep | the field app, their visits, outlets they add, collections and deposits, their travel claims |
| SFA Analyst | reads everything, reports and pages |

## Reports, pages and print formats

**Pages**
- **Field App**: see above.
- **Field Map**:
  - outlets coloured by days since the last visit (green under 7, amber up to 30, red over 30 or never)
  - the day's check-ins and the path between them for each rep
  - the visit list with outcome, order value and geo-fence status
- **Sales Leaderboard**: reps ranked by target achievement, with revenue, visits, strike rate, lines per call, field orders and collections.

**Reports**
| Report | Shows |
|---|---|
| SFA Beat Coverage | planned, visited, skipped, missed and unplanned visits by rep, beat or day |
| SFA Outlet Visit Compliance | visits each outlet got against what its class needs |
| SFA Unvisited Outlets | active outlets not visited for N days, with the rep and last order |
| SFA Rep Productivity | visits per day, strike rate, lines per call, average order, order value, collections, visit length, out-of-fence check-ins |
| SFA Geofence Exceptions | check-ins outside the geo-fence or without GPS |
| SFA Scheme Utilisation | orders, times used, value given and budget used per scheme |
| SFA Collections Summary | cash, cheques and transfers per rep, cash not deposited, collections without a Payment Entry |
| SFA Target vs Achievement | every KPI against its target and the weighted achievement |
| SFA Travel Claims | km, km per day and amounts per rep and month |

**Print formats**
- SFA Route Sheet (the day's outlets with space to write)
- SFA Collection Receipt
- SFA Incentive Statement
- SFA Travel Claim

**Workspace**: six number cards, four charts, shortcuts and links to every list and report. On Frappe v16, a dock with one sidebar per module.

## Automation

A nightly job (also *Run Nightly Jobs Now* in settings):
- makes the journey plans for the week ahead
- closes visits left open from earlier days
- recalculates this month's targets (and last month's during the first three days)
- on the first of the month, resets each outlet's monthly counts

## Demo data

*SalesForge Settings → Load Demo Data* creates:
- four products with prices and three schemes (soap 12+1, cola volume slabs, a value slab with a budget)
- two reps with start points
- 24 outlets around two town centres, 20 of them approved into customers
- four beats with optimised routes

It then plays three weeks of field work through the real code:
- journey plans and check-ins (a few deliberately outside the geo-fence)
- orders as Sales Orders, with collections when a cash account is set
- day logs with GPS and odometer

Finally it sets targets for last month and this month with an incentive plan and a statement, and makes travel claims.

## Running tests

```bash
# pure logic: geography, routes, schedules, schemes, KPIs, incentives (no database)
bench --site your-site.local run-tests --app sales_forge --module sales_forge.tests.test_calculations

# integration: outlets, beats, plans, visits, orders, collections, deposits, targets, claims (needs ERPNext)
bench --site your-site.local run-tests --app sales_forge --module sales_forge.tests.test_sales_forge
```

## Project structure

```
sales_forge/
├── api.py                  # field app, map, leaderboard, settings buttons
├── hooks.py · install.py · tasks.py
├── utils/
│   ├── geo.py              # haversine, geo-fences, nearest neighbour + 2-opt, GPS mileage (pure)
│   ├── beats.py            # beat schedules, coverage, compliance (pure)
│   ├── schemes.py          # free item, quantity and value slab schemes (pure)
│   ├── kpis.py             # strike rate, achievement, incentives, allocation, mileage claims (pure)
│   ├── planning.py         # outlets, beats, journey plans
│   ├── field.py            # day logs, check-in/out, orders, collections, field app data
│   ├── scheme_ops.py       # active schemes, pricing, usage
│   ├── erpnext.py          # custom fields, customers, Sales Orders/Invoices, Payment Entries, revenue
│   ├── targets.py          # targets, incentive statements, travel claims
│   └── reports.py · demo.py · settings.py · roles.py
├── sfa_setup/ sfa_beats/ sfa_visits/ sfa_orders/ sfa_targets/
└── tests/
```

## Contributing

Bug reports, ideas and pull requests are welcome. See [CONTRIBUTING.md](CONTRIBUTING.md) for the development setup, code style and how to run the tests, and use the [issue forms](https://github.com/usama425/SalesForge/issues/new/choose) to report a bug or request a feature.

Security problems should be reported privately as described in [SECURITY.md](SECURITY.md).

## License

MIT. See [license.txt](license.txt).
