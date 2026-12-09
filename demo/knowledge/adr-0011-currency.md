# ADR-0011: Currency

- Status: accepted
- Date: 2026-06-12
- Deciders: warehouse lead, analytics engineer, finance partner
- Shop domain: Northwind Outfitters

## Context

`shop.orders` carries a `currency` code beside `amount_cents`. A prototype converted everything to one currency with a float rate table joined in staging. Rates were mid-market guesses, and the float cast compounded ADR-0007's unit bug. Finance could not explain the chart.

## Decision

Staging does not convert currency. It passes `currency` through and converts cents to dollars of that same currency via ADR-0007. `amount_usd` is the dollar amount of the original currency's major unit (the column suffix is the contract name, not a promise that a foreign currency was converted). If a second currency becomes material, a mart performs conversion with a rated table owned by finance, using numeric rates, and the output column is named `amount_reporting` rather than overloading `amount_usd`.

Until that ADR extension exists, dashboards that mix currencies must split on the `currency` column (see the currency-mix chart). They must not sum across codes.

## Consequences

Agents do not add a rates join while fixing the 100x bug. The 100x bug is a unit error inside one currency. A rates join would make the postmortem unreproducible.

Null currency is a source defect. Do not default it to a code inside staging.

## Refunds

A refund's currency matches its order. Staging does not look that up. If a refund row arrives without a currency column, do not invent one. The current `shop.refunds` extract has `refund_cents` and no currency column. Keep it that way until the extract changes, and still publish `refund_usd` via ADR-0007.
