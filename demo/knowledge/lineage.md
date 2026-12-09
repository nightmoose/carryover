# Shop lineage

Northwind Outfitters shop domain, from source extract to mart. Staging names follow `stg_<source>__<entity>.sql`. Money columns are integer cents in the source and numeric dollars in staging. Timestamps are UTC in staging. Sources are assumed UTC unless documented. Direct identifiers are hashed in staging.

## orders

- Source: `shop.orders` columns `order_id`, `customer_id`, `amount_cents`, `currency`, `created_at`.
- Staging: `stg_shop__orders` (`models/staging/stg_shop__orders.sql`).
- Contract output: `order_id`, `customer_id`, `amount_usd` (from `amount_cents`), `currency`, `created_at_utc`.
- Primary key: `order_id`, tested unique and not null.
- Marts: `fct_orders` (one row per order) and `mart_revenue` (daily gross, later net of refunds).
- Grain of the mart: one row per UTC date after `created_at_utc` is truncated to a day. Do not truncate before the zone conversion.

The current fixture's orders model is the known-bad example: it exposes `amount_cents` as `revenue` through a float cast. That is not the contract. Session work replaces it with the ADR-0007 expression. Until that lands, `mart_revenue` must not be built on the float column.

## customers

- Source: `shop.customers` columns `customer_id`, `email`, `phone`, `created_at`.
- Staging: `stg_shop__customers`.
- Contract output: `customer_id`, `email_hash`, `phone_hash`, `created_at_utc`.
- Primary key: `customer_id`.
- Mart: `dim_customers` at one row per shopper. The dimension joins to facts on `customer_id`. It does not carry raw email or phone.
- Hashes exist so a dedupe job can compare shoppers without copying the identifier into the mart schema.

## payments

Payments are part of the shop domain map and are not yet a staging model in the fixture.

- Source (expected): `shop.payments` with `payment_id`, `order_id`, `amount_cents`, `status`, `created_at`.
- Staging (planned): `stg_shop__payments`.
- Contract output: `payment_id`, `order_id`, `amount_usd`, `status`, `created_at_utc`.
- Primary key: `payment_id`.
- Mart: `fct_payments`, one row per payment attempt. Successful payments reconcile to `fct_orders.amount_usd`. A mismatch is a finance exception, not a reason to cast either side to float.
- Do not invent `stg_shop__payments` while fixing orders or refunds unless the task asks for it. The name, the cents rule, and the UTC rule already apply when the model is added.

## refunds

- Source: `shop.refunds` columns `refund_id`, `order_id`, `refund_cents`, `reason`, `created_at`.
- Staging (to be added): `stg_shop__refunds`.
- Contract output: `refund_id`, `order_id`, `refund_usd`, `reason`, `created_at_utc`.
- Primary key: `refund_id` with unique and not_null in `models/staging/schema.yml`.
- Mart: `mart_revenue` nets refunds from order dollars on the UTC day of the refund, not the day of the original order, unless an ADR says otherwise. ADR-0007's follow-up says the cents rule applies to refunds. Reason is a free-text operational code, not PII, and may pass through.
- There is no refunds model in the fixture yet. Adding it without `refund_usd` recreates the October incident with the opposite sign.

## How to read a hop

Each hop is allowed to rename and retype. It is not allowed to change grain. Staging stays at source grain. Aggregation begins in marts. A staging model that groups by day is a grain change and needs an ADR (ORG-ADR-01) before it merges.

```text
shop.orders     -> stg_shop__orders    -> fct_orders -> mart_revenue
shop.customers  -> stg_shop__customers -> dim_customers
shop.payments   -> stg_shop__payments  -> fct_payments
shop.refunds    -> stg_shop__refunds   -> mart_revenue (net)
```

## Join keys

- orders to customers: `customer_id`
- payments to orders: `order_id`
- refunds to orders: `order_id`
- never join shoppers on `email_hash` unless the task is deduplication. The operational key is `customer_id`.

## Columns that must not cross a hop raw

`email`, `phone`, `ip_address`, any `*_cents` published as dollars, any timestamp that is not suffixed `_utc`.
