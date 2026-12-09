# Postmortem: revenue dashboard 100x too high (October 2026)

- Incident window: 2026-10-14 09:10 UTC through 2026-10-14 16:40 UTC
- Severity: finance-visible, customer-invisible
- Status: closed, follow-up still binding

## Summary

The daily revenue dashboard showed numbers about 100x too high (about 100 times too large). A staging model summed `amount_cents` as if the integer were already dollars. The fix is the ADR-0007 pattern: `cast(amount_cents as numeric(18,2)) / 100 as amount_usd`. The same applies to every money column, including refunds.

## Impact

Shop operations did not charge anyone the inflated figure. The storefront reads the operational database, not the warehouse. The damage was internal. The morning finance stand-up quoted a daily gross that was two orders of magnitude above the payments file. A merchandising lead paused a promotion because the dashboard said the promotion had already "beaten the month." Support staffing was almost increased for a demand spike that did not exist. No shopper email, phone number, or address was involved. The bug was a unit error, not a privacy incident.

## Timeline (UTC)

- 2026-10-13, late afternoon: a staging change to `stg_shop__orders` replaced a missing amount column with `cast(amount_cents as float) as revenue` so a chart would "show something."
- 2026-10-14 09:10: the refreshed dashboard crossed the page-view threshold and the finance partner noticed the gross.
- 2026-10-14 09:40: on-call compared one order in the operational store (25.99) with the warehouse row (2599.0).
- 2026-10-14 11:05: the bad alias was confirmed on a sample of 50 orders. Every row was `cents` published as a float dollar.
- 2026-10-14 15:10: staging was corrected to the numeric(18,2) divide-by-100 pattern and the dashboard was rebuilt from staging, not patched in the chart.
- 2026-10-14 16:40: finance signed the rebuilt day. The promotion pause was lifted.

## Root cause

`amount_cents` is an integer count of cents. Casting it to float does two wrong things at once. It leaves the magnitude 100 times too large, and it picks a binary type that cannot represent tenths of a dollar. The column was then named `revenue`, which the dashboard sums with no further conversion. The model author was trying to unblock a chart and did not read ADR-0007.

The checker now flags both the float cast and a cents column that is not exposed as `<name>_usd`.

## What we did not do

We did not divide by 100 in the dashboard only. That would have left every other consumer wrong. We did not keep the `revenue` alias in staging. Revenue is a mart concept once refunds exist. Staging publishes `amount_usd`.

## Follow-up, still in force

The same applies to every money column, including refunds. `refund_cents` must become `refund_usd` with `cast(refund_cents as numeric(18,2)) / 100`. A future staging model for refunds that copies the October pattern (`cast(refund_cents as float) as refund_amount`, or `refund_cents as dollars`) repeats the incident with the opposite sign on net revenue. Payments, when they are modeled, follow the same cents contract.

Anyone who finds a new money column in a shop extract writes it down as a decision and, if the column is not already covered by ADR-0007, promotes a memory so the next agent does not rediscover it from a broken chart.

## Detection that worked

A human compared one known order. That is slow. The durable detection is the staging checker plus the contract tests on `order_id`. The dashboard did not have a test that revenue per order was within a band of the source cents divided by 100. That comparison now belongs in review: spot-check `amount_usd * 100` against `amount_cents` for a handful of ids before merge.

## Sample that showed the bug

The table uses illustrative ids, not production keys. `wrong_float_as_dollars` is what the October model published. `amount_usd` is the ADR-0007 value.


| oct id | amount_cents | wrong_float_as_dollars | amount_usd |
| --- | ---: | ---: | ---: |
| oct-10000 | 1999 | 1999.0 | 19.99 |
| oct-10001 | 2136 | 2136.0 | 21.36 |
| oct-10002 | 2273 | 2273.0 | 22.73 |
| oct-10003 | 2410 | 2410.0 | 24.10 |
| oct-10004 | 2547 | 2547.0 | 25.47 |
| oct-10005 | 2684 | 2684.0 | 26.84 |
| oct-10006 | 2821 | 2821.0 | 28.21 |
| oct-10007 | 2958 | 2958.0 | 29.58 |
| oct-10008 | 3095 | 3095.0 | 30.95 |
| oct-10009 | 3232 | 3232.0 | 32.32 |
| oct-10010 | 3369 | 3369.0 | 33.69 |
| oct-10011 | 3506 | 3506.0 | 35.06 |
| oct-10012 | 3643 | 3643.0 | 36.43 |
| oct-10013 | 3780 | 3780.0 | 37.80 |
| oct-10014 | 3917 | 3917.0 | 39.17 |
| oct-10015 | 4054 | 4054.0 | 40.54 |
| oct-10016 | 4191 | 4191.0 | 41.91 |
| oct-10017 | 4328 | 4328.0 | 43.28 |
| oct-10018 | 4465 | 4465.0 | 44.65 |
| oct-10019 | 4602 | 4602.0 | 46.02 |
| oct-10020 | 4739 | 4739.0 | 47.39 |
| oct-10021 | 4876 | 4876.0 | 48.76 |
| oct-10022 | 5013 | 5013.0 | 50.13 |
| oct-10023 | 5150 | 5150.0 | 51.50 |
| oct-10024 | 5287 | 5287.0 | 52.87 |
| oct-10025 | 5424 | 5424.0 | 54.24 |
| oct-10026 | 5561 | 5561.0 | 55.61 |
| oct-10027 | 5698 | 5698.0 | 56.98 |
| oct-10028 | 5835 | 5835.0 | 58.35 |
| oct-10029 | 5972 | 5972.0 | 59.72 |
