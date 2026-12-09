# ADR-0002: Naming

- Status: accepted
- Date: 2026-01-23
- Deciders: warehouse lead, analytics engineer, finance partner
- Shop domain: Northwind Outfitters

## Context

Models named `orders_clean`, `orders_final`, and `orders_v3` were all staging. Reviewers could not tell source from entity. A double-build of customers landed as `customer.sql` and `customers_hashed.sql`.

## Decision

Staging files are `stg_<source>__<entity>.sql` with two underscores between source and entity. The shop source is `shop`. Entities in scope are `orders`, `customers`, `refunds`, and, when modeled, `payments`.

Column names in staging are snake_case. Identifiers keep the source key name (`order_id`, `customer_id`, `refund_id`, `payment_id`). Money uses the `_usd` suffix after conversion. Timestamps use the `_utc` suffix. Hashed identifiers use the `_hash` suffix. Do not abbreviate (`amt`, `cust`, `ts`).

## Consequences

The checker (PRJ-NAME-01) rejects staging filenames that do not match. Marts are free to use `fct_` and `mart_` and `dim_` and are not forced through the staging pattern. A staging model placed outside `models/staging/` is still wrong even if the file name matches; the folder is part of the contract.

## Examples

- Valid: `models/staging/stg_shop__orders.sql`
- Invalid: `models/staging/stg_shop_orders.sql`
- Invalid: `models/staging/orders.sql`
- Invalid: `models/marts/stg_shop__orders.sql` (right name, wrong layer)

## Edge cases

Entity names may contain underscores after the double underscore (`stg_shop__order_items.sql`). The source segment does not contain underscores. If a new source arrives with a multi-word name, write an ADR before inventing a separator.
