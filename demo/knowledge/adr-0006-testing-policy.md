# ADR-0006: Testing policy

- Status: accepted
- Date: 2026-03-20
- Deciders: warehouse lead, analytics engineer, finance partner
- Shop domain: Northwind Outfitters

## Context

Models shipped with a schema file that listed columns and no tests. Duplicated `order_id` values reached `mart_revenue` and doubled a Sunday. Another model was never listed in `schema.yml`, so a rename of the file left a ghost entry and an untested new file.

## Decision

PRJ-TEST-01. Every staging model is listed in `models/staging/schema.yml`. The primary key column has `unique` and `not_null`. The primary key is the singular entity name plus `_id`.

Additional `not_null` tests on contract columns (`amount_usd`, `created_at_utc`, `email_hash`) are encouraged and are not a substitute for the primary key pair. A test that only checks `not_null` on `order_id` still fails review and fails the checker.

The checker is regex-level and runs without a warehouse. It does not execute the SQL. dbt tests still run in CI when a warehouse is attached. Both are required. Neither waives the other.

## Consequences

Adding `stg_shop__refunds.sql` without a schema entry is an incomplete task even if the SQL is perfect. The schema entry names `refund_id` and lists `unique` and `not_null`.

Do not attach `unique` to `customer_id` on the orders model. Many orders share a shopper. The unique key of orders is `order_id`.

## Not tested here

Row counts against the source, accepted values of `currency`, and relationships from `customer_id` to customers are valuable and out of scope for the text checker. Add them in schema when you touch the model for another reason. Do not remove the primary key tests to "make CI faster."
