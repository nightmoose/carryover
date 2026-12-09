# ADR-0009: Snapshotting

- Status: accepted
- Date: 2026-05-08
- Deciders: warehouse lead, analytics engineer, finance partner
- Shop domain: Northwind Outfitters

## Context

Finance asked what `dim_customers` looked like on the day an order was placed, not what it looks like today. A slowly changing dimension was added once, without a strategy, and it stored raw email because it copied a staging model from before ADR-0004.

## Decision

Snapshots are allowed on dimensions and on staging only under these rules:

- The snapshot inherits the staging contract. Hashed identifiers stay hashed. Money stays numeric dollars. Timestamps stay `*_utc`. A snapshot is not a new place to fix a bad cast, and it is not a place to undo a hash.
- Strategy is `timestamp` on `created_at_utc` for append-only entities, or `check` on a named set of columns for dimensions. The strategy is written in the model config.
- Snapshot tables are not inputs to the daily gross dashboard. That dashboard reads current staging through marts. Snapshots answer historical questions and are labeled as such in the dashboard catalog if a chart uses them.
- Taking a snapshot of a model that fails the checker is forbidden. Fix the model, then snapshot. Otherwise the snapshot freezes the incident.

## Consequences

Deleting a snapshot to hide a bad column is an incident of its own. Prefer a forward rebuild if the snapshot was taken after the contract was corrected. If a snapshot from before ADR-0004 contains raw email, the warehouse lead revokes analyst grants on that table and the table is dropped after consumers are confirmed gone. Do not hash in place with an update that leaves the raw column beside the hash.

## Orders

Orders are immutable. A snapshot of orders is rarely worth its cost. If finance needs "as booked," the booking amounts are already the staging `amount_usd` at insert time. Refunds do not rewrite that column. Netting happens in the mart.
