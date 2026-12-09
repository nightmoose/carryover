# ADR-0001: Warehouse layering

- Status: accepted
- Date: 2026-01-16
- Deciders: warehouse lead, analytics engineer, finance partner
- Shop domain: Northwind Outfitters

## Context

Shop reporting grew as one folder of SQL files that both cleaned columns and defined "revenue." When the finance definition of revenue changed, every cleaning rule was at risk of being edited in the same patch. Agents and new analysts could not tell a rename from a metric change.

## Decision

Three layers, and only three, for the shop domain.

1. Source extracts (`shop.*`) are owned by the extract job. Warehouse SQL does not write them.
2. Staging (`stg_<source>__<entity>`) is one row per source entity. It renames, types, hashes identifiers, converts money, and normalizes time. It does not aggregate and it does not define net revenue.
3. Marts define business metrics. `mart_revenue` is allowed to subtract refunds from orders. Staging is not.

Intermediate models are allowed only when a mart would otherwise repeat a join three times, and they live outside `models/staging` so the staging name rule does not apply. They still may not use `select *`.

## Consequences

A bug in a unit (cents versus dollars, raw email, local timestamps) is fixed once, in staging, and every mart inherits it. A bug in a definition (gross versus net, order-day versus refund-day) is fixed in the mart and does not reopen the staging contract.

Agents must not "just aggregate in staging because the task says dashboard." The dashboard reads a mart. If the mart does not exist yet, say so in the decision trace instead of collapsing the layers.

## Edge cases

- A source table with no shopper identifiers still passes through staging so the name, tests, and time rules have one front door.
- A one-off finance question is a query with a deadline, not a new staging model, and it is not merged.
- Killing a layer "temporarily" is how the October model appeared: a staging file that published a metric named `revenue`.
