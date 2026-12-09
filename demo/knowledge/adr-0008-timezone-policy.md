# ADR-0008: Timezone policy

- Status: accepted
- Date: 2026-04-17
- Deciders: warehouse lead, analytics engineer, finance partner
- Shop domain: Northwind Outfitters

## Context

Shop extracts store `created_at` without a zone indicator. Sources are assumed UTC unless documented. One model assumed the warehouse session zone. Another converted to UTC in staging and again in the mart. Orders placed in the evening moved between dates depending on which model a chart used. Daily gross on the finance dashboard did not match daily gross on the operations board.

## Decision

LOB-TIME-01. Staging converts once:

```sql
created_at at time zone 'UTC' as created_at_utc
```

The output name ends in `_utc`. Marts and charts use `*_utc` and do not convert again. The shop day for every dashboard in the catalog is the UTC date. There is no "local office day" metric unless a future ADR defines one and gives it a different column name.

The source column is not selected beside the converted column. Publishing both invites the next model to pick the wrong one.

## Consequences

A filter `where created_at >= '2026-10-14'` in a mart is a bug if `created_at` is the raw column, and it is also a bug if the column was already converted and the filter converts it again. The legal filter uses `created_at_utc` and a UTC literal.

Agents fixing money bugs must not strip the UTC expression to "simplify" the select list. The orders fixture keeps the UTC expression even while the amount cast is wrong. Leave the correct line alone.

## DST

UTC has no daylight-saving transition. That is the point. A local zone abbreviation in a cast (`PST`, `PDT`) is rejected in review even if the checker only pattern-matches `UTC`.
