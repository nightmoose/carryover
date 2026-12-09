# ADR-0005: Source freshness

- Status: accepted
- Date: 2026-03-06
- Deciders: warehouse lead, analytics engineer, finance partner
- Shop domain: Northwind Outfitters

## Context

A Monday dashboard showed Sunday as a record day. The extract job had stalled on Saturday. The mart refreshed on top of Saturday's data and stamped the chart with Monday's run time. On-call treated a fresh chart as fresh data.

## Decision

Each shop source declares an expected interval of one hour. An extract older than two hours during the shop day is late. Late extracts page the extract owner. Marts do not refresh over a late extract just to turn a tile green.

Staging models do not encode freshness. They cannot: a view has no arrival timestamp of its own beyond the source column. The freshness board in the dashboard catalog reads extract metadata, not `amount_usd`.

## Consequences

A revenue incident and a freshness incident are different pages. The October 2026 incident was fresh data with a wrong unit. A stalled extract is right units and an old day. The hand-off note must say which one it is.

If `created_at` on the newest source row is hours behind the wall clock, suspect freshness or a time-zone filter (LOB-TIME-01) before you suspect cents.

## Shop day

The shop day is the UTC date. "Morning" in a local office is not the boundary used in tests. See ADR-0008.
