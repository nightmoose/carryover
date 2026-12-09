# ADR-0003: Incremental strategy

- Status: accepted
- Date: 2026-02-06
- Deciders: warehouse lead, analytics engineer, finance partner
- Shop domain: Northwind Outfitters

## Context

Full refreshes of shop orders were cheap at launch and stopped being cheap. A well-meaning incremental model filtered on `created_at` in the source zone and silently dropped or double-counted the evening boundary. Another incremental model used `merge` on a non-unique key and duplicated `order_id`.

## Decision

Staging models in this fixture are views. They are not incremental. Correctness of the contract matters more than compute for the current shop volume. If a staging model must become incremental later, all of the following are required in the same change:

- The filter column is `created_at_utc` (or the entity's `*_utc` column), never the raw source timestamp.
- The unique key is the primary key (`order_id`, `customer_id`, `refund_id`, `payment_id`).
- The strategy is stated in the model config and reviewed as a grain-sensitive change (ORG-ADR-01 applies if the key changes).
- A backfill plan is in the decision trace, including how late-arriving refunds are picked up. Refunds arrive after the order. An incremental orders model that never revisits a day will miss nothing about the order, but the net-revenue mart must still see late refunds. Prefer incremental on the mart's refund side over mutating historical order rows.

## Consequences

Agents do not add `is_incremental()` blocks while fixing a unit bug. That change is unrelated and high risk. The October fix was a cast, not a strategy change.

## Late data

Orders are immutable once `order_id` is assigned. Payments may move from `authorized` to `captured`. Refunds insert new rows; they do not update the order row. Incremental designs should append refunds and payment attempts, not rewrite orders in place.
