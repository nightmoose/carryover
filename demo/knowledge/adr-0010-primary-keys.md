# ADR-0010: Primary keys

- Status: accepted
- Date: 2026-05-22
- Deciders: warehouse lead, analytics engineer, finance partner
- Shop domain: Northwind Outfitters

## Context

Two staging models used `customer_id` as a unique test on orders. The test failed as soon as a shopper placed a second order, and the author deleted the test instead of correcting the key. Another model had no key at all and joined payments in a way that duplicated orders.

## Decision

Each staging entity has one primary key:

- `stg_shop__orders`: `order_id`
- `stg_shop__customers`: `customer_id`
- `stg_shop__refunds`: `refund_id`
- `stg_shop__payments`: `payment_id`

The key is `unique` and `not_null` in `models/staging/schema.yml`. Foreign keys (`customer_id` on orders, `order_id` on refunds and payments) are `not_null` when the source guarantees them, and they are not `unique`.

The singular-name rule is how the checker infers the key: the entity `orders` yields `order_id`. Do not name a key `orders_id` or `id`.

## Consequences

Composite keys are out of pattern. If an entity truly has no single id, stop and write an ADR before modeling it. Do not concatenate columns in staging and hash them into a surrogate just to satisfy the test. Payments have `payment_id` even when many payments share an `order_id`.

A failed unique test is a data bug or a join bug. It is not cleared by removing the test.
