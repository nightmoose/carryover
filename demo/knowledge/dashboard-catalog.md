# Dashboard catalog

The BI catalog for Northwind Outfitters. Descriptions are here so an agent can tell a finance chart from an operations chart. None of these pages define column contracts. If a chart looks wrong, fix the model that feeds it. Do not add a divide, a hash, or a time-zone conversion in the chart layer.

Owners below are roles, not people.

## Finance

### Daily gross
- Grain: one row per UTC date.
- Source model: `mart_revenue` gross, which must read `amount_usd`, never `amount_cents` and never a float alias named `revenue`.
- Question it answers: what did the shop take in before refunds?
- Known failure: values about 100 times too high when staging published cents as dollars (October 2026).

### Daily net
- Grain: one row per UTC date.
- Source model: `mart_revenue` net = order `amount_usd` minus refund `refund_usd` on the refund's UTC day.
- Question it answers: what remains after refunds?
- Known failure: net collapses when refunds are subtracted as raw cents.

### Currency mix
- Grain: one row per UTC date and `currency`.
- The shop is predominantly one currency. A sudden second currency is a source defect until finance confirms a new market. Do not convert currencies inside staging. ADR-0011 forbids silent conversion.

### Order value distribution
- Grain: one row per order.
- Uses `amount_usd`. Bins are 0-25, 25-75, 75-200, 200+. The bins are display logic. They are not a reason to cast to float.

## Shopper

### New shoppers
- Grain: one row per UTC date of `created_at_utc` on `dim_customers`.
- Does not display email or phone. A tile that asks for "sample email" is refused.

### Repeat purchase
- Grain: shopper, counted by `customer_id` with two or more orders.
- Join key is `customer_id`, not `email_hash`.

## Operations

### Refund reasons
- Grain: one row per refund.
- Shows `reason` and `refund_usd`. Reason codes are operational (`size`, `late`, `damaged`, `changed_mind`). Free text that looks like an email address is still not selected from the customer table.

### Payment success
- Planned, once `stg_shop__payments` exists.
- Grain: one row per payment attempt.
- Success rate is attempts with status `captured` over all attempts. It is not a money chart. Do not sum `amount_cents` to draw it.

### Freshness board
- Shows source extract age in minutes for `shop.orders`, `shop.customers`, `shop.refunds`, and (when present) `shop.payments`.
- This board is the on-call companion. It has no money columns on purpose.

## Merchandising (decoys)

These dashboards are real and easy to confuse with revenue work. They do not authorize a staging change.

### Attachment rate
- Share of orders that include a care item. Built from the operational catalog feed, not from `amount_cents`.

### Size curve
- Units by size code for the last 28 UTC days. No prices, no shopper identifiers.

### Return rate by size
- Refund counts divided by units, by size code. Uses refund counts, not `refund_cents`. If you need money, you are on the wrong dashboard.

### Campaign calendar
- A list of named campaigns and their UTC start and end. No performance numbers. Performance is the finance daily gross, filtered by campaign id once that column exists. It does not exist on `shop.orders` today. Do not add it as part of a revenue-unit fix.

## How to add a dashboard

1. Name the mart and the grain in this catalog before you build the chart.
2. Confirm every money field is `*_usd` from staging.
3. Confirm every timestamp on the chart is `*_utc`.
4. Confirm the chart does not request `email`, `phone`, or `ip_address`.
5. Ask for review (ORG-REV-01). A dashboard that encodes a new business definition needs an ADR (ORG-ADR-01).
