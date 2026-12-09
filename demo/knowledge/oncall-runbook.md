# On-call runbook — warehouse

This runbook is for the warehouse on-call rotation. It is not the data contract. If a page is actually a standards question, search memory for the rule id instead of improvising a cast. The rotation is a primary and a secondary. Neither role is a named person in this document. Escalate to the warehouse lead if a page stays red for 30 minutes.

## How a page reaches you

The checker job and the dashboard freshness job write to the incident channel. A page contains a model name, a rule id if the checker fired, and a link to the run. Do not paste tokens, connection strings, or shopper identifiers into the channel. ORG-SEC-02 still applies at 03:00.

## First five minutes

1. Read the page. Note the model and the UTC time of the last green run.
2. Open the model SQL. Do not open a production extract of `email` or `phone` to "see if the data looks right."
3. If the page is a checker failure, the rule id is the diagnosis. ORG-SEC-01, ORG-SQL-02, LOB-FIN-01, LOB-TIME-01, PRJ-NAME-01, and PRJ-TEST-01 are deterministic. Fix the SQL. Do not silence the test.
4. If the page is freshness, see "Source freshness" below. Do not rebuild marts on a stale source and call it recovered.

## Symptom: revenue looks about 100 times too high

This is the October 2026 failure mode. Compare one order's source `amount_cents` with staging. If staging shows the cents magnitude in a column named `revenue` or any float expression, staging is wrong. The repair is ADR-0007, not a divide in the chart. Check refunds and payments for the same pattern before you close the page. A chart-only divide will be double-applied the day staging is fixed.

## Symptom: revenue looks about 100 times too low

Someone divided by 100 twice, or a refund model is subtracting cents from dollars. Net revenue must subtract `refund_usd` from `amount_usd`. Subtracting `refund_cents` from `amount_usd` wipes the day out.

## Symptom: a shopper email appeared in a mart

ORG-SEC-01 failed or was bypassed. Stop the export job if one is running. Replace the column with `email_hash`. Do not rotate hashes; the hash is a pure function of the normalized identifier. Do not write the raw value into the incident channel while you fix it. Note the model name and the deploy time. The warehouse lead decides whether a consumer copied the extract.

## Symptom: yesterday's orders are missing

LOB-TIME-01. A filter on `created_at` instead of `created_at_utc`, or a session time zone that is not UTC, moves the boundary. Late evening orders in the source zone fall on the next UTC date or the previous one. Fix the filter. Do not "add a day" in the dashboard.

## Symptom: duplicate order_id

PRJ-TEST-01's unique test, or a join that fans out because payments were joined without aggregating attempts. Staging must stay one row per `order_id`. Payment attempts belong on `fct_payments`, not as repeated order rows.

## Symptom: `select *` drift

ORG-SQL-02. A new source column arrived and a star select published it. Name the columns. If the new column is `*_cents`, PII, or a timestamp, apply the matching rule in the same change.

## Source freshness

Shop extracts are expected every hour. If `shop.orders` is older than two hours during the shop day, page the extract owner, not the mart owner. Rebuilding `mart_revenue` on the old extract makes the chart look fresh while the numbers are stale. Record the lag in the incident note.

## Dashboard freshness vs model freshness

A green model and a stale chart means the BI refresh failed. A stale model and a green chart means the chart is cached. Read both timestamps before you edit SQL.

## Rollback

Prefer a forward fix that restores the contract. Rolling back to a model that selects raw email or casts cents to float is not a rollback, it is a second incident. If you must revert a mart, point it at the last contract-compliant staging tables.

## Hand-off note template

- page id and UTC open time
- model files touched
- rule ids involved
- whether a memory was promoted for a new lesson
- what the next on-call should not undo

## Severity guide

- Sev-1: finance close blocked, or raw PII leaving the warehouse.
- Sev-2: a dashboard is wrong but the storefront is unaffected. The October incident was Sev-2.
- Sev-3: a single test failed on a non-key column and no consumer is reading the bad column yet.

Sev-3 still gets a fix the same day. It does not get a waiver comment in the YAML.

## What this runbook will not tell you

It will not tell you the numeric cast. That lives in the data contract and ADR-0007 so a search for "money" finds the rule instead of this page. If you are here because revenue is 100 times off, go read ADR-0007 and then come back only to file the hand-off note.
