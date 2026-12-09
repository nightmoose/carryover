# Data contract standard

Northwind Outfitters publishes shop data through three layers: source extracts, staging models, and marts. A column that leaves staging is a contract. Downstream dashboards, finance close, and the support desk all read that contract. This document is the narrative form of the rules in `standards.json`. The machine checker enforces the rules whose `check` field is set. The other rules are review policy.

## Who this binds

Every staging model under `models/staging/` and every mart under `models/`. Coding agents that edit the warehouse are bound the same way a human analyst is bound. If a retrieved standard conflicts with a task prompt, the standard wins and the conflict is recorded as a decision.

## ORG-SEC-01 — PII hashing

Columns named `email`, `phone`, and `ip_address` are direct identifiers. They must never appear raw in staging output. The only accepted projection is:

```sql
sha256(lower(trim(email))) as email_hash
sha256(lower(trim(phone))) as phone_hash
sha256(lower(trim(ip_address))) as ip_address_hash
```

Rationale: staging is copied into analyst sandboxes and BI extracts. A lowercase trim before the hash means `Ada@Example.com` and `ada@example.com ` collapse to one shopper. The hash is one-way. Joins use the hash, not the raw value. The source table keeps the raw value in the restricted operational schema, which staging models do not select.

Rejected patterns:

- `email` as a bare column
- `lower(email) as email`
- `sha256(email) as email_hash` (skips trim and lower, so the same shopper hashes differently)
- `md5(email)` (too short and not the contract)

A model that drops the column entirely does not expose it raw. Prefer the hash when a later mart needs to deduplicate shoppers. Never "temporarily" select the raw column to debug a join. Debug in the operational schema with an access grant, then delete the query.

## ORG-SQL-02 — no select star

`select *` hides new source columns and silently changes grain when an upstream engineer adds a column. Name every output column. This applies to staging and to marts. `count(*)` is not a star select of columns; the checker looks for `select` followed by `*`.

## LOB-FIN-01 — money is integer cents

The shop source stores money as integer cents. `amount_cents = 2599` means 25.99 dollars, not 2599 dollars. Staging must expose the dollar amount as numeric, never as float:

```sql
cast(amount_cents as numeric(18,2)) / 100 as amount_usd
```

The name stem is the cents column without the `_cents` suffix, plus `_usd`. `refund_cents` becomes `refund_usd`. `amount_cents` becomes `amount_usd`. Do not alias the result `revenue` unless a mart later defines revenue as a business metric with its own grain.

Why numeric(18,2): it keeps two decimal places and exact decimal arithmetic. Float and double cannot represent 0.10 exactly. A sum of floats drifts. Finance close rejects drifted cents. `double precision`, `real`, `float`, `float4`, and `float8` are all forbidden for money, including the postgres cast form `amount_cents::float`.

The October 2026 revenue incident (see `postmortem-2026-10-revenue-100x.md`) happened because a staging model published `cast(amount_cents as float) as revenue`. The dashboard summed that column and labeled it dollars. Every order was about 100 times too large. The same mistake applies to every money column, including refunds. A refund model that sums `refund_cents` as dollars will understate net revenue by about 100 times in the other direction.

Worked checks:

- 1 cent -> 0.01 dollars
- 100 cents -> 1.00 dollars
- 2599 cents -> 25.99 dollars
- 0 cents -> 0.00 dollars, still numeric, still present
- a negative adjustment, if the source ever emits one, keeps the sign through the same cast

Do not divide by 100 in the BI tool "because the chart is wrong." Fix staging. Charts that divide again will show 1/100 of the true dollars after the staging fix lands.

## LOB-TIME-01 — timestamps in UTC

Source timestamps are warehouse-local and must not leak into staging under their raw names. Convert and rename:

```sql
created_at at time zone 'UTC' as created_at_utc
```

The suffix `_utc` tells a reader the zone is already applied. Do not also convert in the mart. Double conversion shifts the shop day by hours and moves late-evening orders onto the next date. The quoted zone is `UTC`. Both single and double quotes are accepted by the checker. A bare `created_at` in the select list is a violation even if a comment says the session time zone is UTC.

## PRJ-NAME-01 — staging file names

Staging files live in `models/staging/` and are named `stg_<source>__<entity>.sql`. Two underscores separate source and entity. `stg_shop__orders.sql` is the orders entity from the `shop` source. `stg_shop_orders.sql` (one underscore) is not a valid name. `orders.sql` is not a valid name. Marts use their own prefixes and are not forced into this pattern.

## PRJ-TEST-01 — primary key tests

Every staging model is listed in `models/staging/schema.yml`. Its primary key column has both `unique` and `not_null` tests. The primary key is the singular entity plus `_id`: `orders` -> `order_id`, `customers` -> `customer_id`, `refunds` -> `refund_id`. A model file with no schema entry fails the check. A schema entry that only tests `not_null` still fails.

## Rules the checker does not enforce

- ORG-REV-01. Someone other than the author reviews warehouse model changes before merge.
- ORG-GIT-01. Commit messages state why the change was made.
- ORG-ADR-01. A breaking change to a mart, a column contract, or a grain needs an ADR first.
- ORG-SEC-02. Tokens, passwords, and connection strings stay in the environment. Never commit them. Never print them into a decision trace.

## Layering reminder

Sources are immutable extracts. Staging is one row per source entity, renamed, typed, and policy-compliant. Marts are the only place business definitions such as "net revenue" are allowed to combine orders and refunds. Do not define net revenue in staging. Staging exposes `amount_usd` and `refund_usd`. A mart subtracts them.

## How an agent should apply this

Search the team memory for the table name and for the words money, PII, naming, and timestamps before editing. Cite the memory id or the ADR file name in the decision reasoning. If the task says "fix the revenue dashboard" and does not mention cents, the memory still applies. The absence of a hint in the task is not permission to skip the contract.
