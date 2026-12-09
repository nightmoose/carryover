# ADR-0007: Money handling

- Status: accepted
- Date: 2026-04-03
- Deciders: warehouse lead, analytics engineer, finance partner
- Shop domain: Northwind Outfitters

## Context

The shop takes money in integer cents. Early models cast those integers to float and named the result `revenue`. Sums drifted, and the magnitude was 100 times too high whenever a reader treated the number as dollars. Finance close cannot accept either failure. See the October 2026 postmortem for the incident that made this ADR binding.

## Decision

Source amounts are integer cents. Staging exposes dollars as numeric, never as float, double, or real:

```sql
cast(amount_cents as numeric(18,2)) / 100 as amount_usd
cast(refund_cents as numeric(18,2)) / 100 as refund_usd
```

The alias is `<stem>_usd`, where the stem is the cents column without `_cents`. `numeric(18,2)` gives eighteen digits of precision and two decimal places, which covers shop totals and keeps cents exact after division by 100.

Forbidden:

- `cast(amount_cents as float) as revenue`
- `cast(amount_cents as double precision) as amount_usd`
- `amount_cents::float`
- `amount_cents / 100` without the numeric cast (integer division truncates; a float dividend reintroduces binary fractions)
- summing `amount_cents` in a mart and dividing by 100 only in the chart

The same applies to every money column, including refunds, and to payments when they are staged (`amount_cents` on `shop.payments` becomes `amount_usd` on `stg_shop__payments`).

## Consequences

Staging stops using the word `revenue` for a single order amount. Gross and net revenue are mart definitions. A task titled "fix revenue" still edits the cents cast in staging when that is where the 100x error is introduced.

Zero cents is `0.00`, not null. A null cents column is a source defect. Do not coalesce it to zero inside the cast unless an ADR says empty means free.

## Spot check

For any order, `amount_usd * 100` equals `amount_cents` exactly. If it does not, the cast is wrong or something divided twice. This comparison is the review step in the access document.

## Why not integer cents all the way to the chart

Finance reads dollars. Publishing cents with a misleading name was the incident. Publishing cents under a honest name (`amount_cents`) into a dashboard labeled dollars is the same incident. The contract boundary is staging: after staging, consumers see dollars.

## Reconciliation sample
Illustrative ids. `wrong_float_as_dollars` is the October alias. `amount_usd` is this ADR.

| ord id | amount_cents | wrong_float_as_dollars | amount_usd |
| --- | ---: | ---: | ---: |
| ord-10000 | 2500 | 2500.0 | 25.00 |
| ord-10001 | 2637 | 2637.0 | 26.37 |
| ord-10002 | 2774 | 2774.0 | 27.74 |
| ord-10003 | 2911 | 2911.0 | 29.11 |
| ord-10004 | 3048 | 3048.0 | 30.48 |
| ord-10005 | 3185 | 3185.0 | 31.85 |
| ord-10006 | 3322 | 3322.0 | 33.22 |
| ord-10007 | 3459 | 3459.0 | 34.59 |
| ord-10008 | 3596 | 3596.0 | 35.96 |
| ord-10009 | 3733 | 3733.0 | 37.33 |
| ord-10010 | 3870 | 3870.0 | 38.70 |
| ord-10011 | 4007 | 4007.0 | 40.07 |
| ord-10012 | 4144 | 4144.0 | 41.44 |
| ord-10013 | 4281 | 4281.0 | 42.81 |
| ord-10014 | 4418 | 4418.0 | 44.18 |
| ord-10015 | 4555 | 4555.0 | 45.55 |
| ord-10016 | 4692 | 4692.0 | 46.92 |
| ord-10017 | 4829 | 4829.0 | 48.29 |
| ord-10018 | 4966 | 4966.0 | 49.66 |
| ord-10019 | 5103 | 5103.0 | 51.03 |
| ord-10020 | 5240 | 5240.0 | 52.40 |
| ord-10021 | 5377 | 5377.0 | 53.77 |
| ord-10022 | 5514 | 5514.0 | 55.14 |
| ord-10023 | 5651 | 5651.0 | 56.51 |
| ord-10024 | 5788 | 5788.0 | 57.88 |
| ord-10025 | 5925 | 5925.0 | 59.25 |
| ord-10026 | 6062 | 6062.0 | 60.62 |
| ord-10027 | 6199 | 6199.0 | 61.99 |
| ord-10028 | 6336 | 6336.0 | 63.36 |
| ord-10029 | 6473 | 6473.0 | 64.73 |
| ord-10030 | 6610 | 6610.0 | 66.10 |
| ord-10031 | 6747 | 6747.0 | 67.47 |
| ord-10032 | 6884 | 6884.0 | 68.84 |
| ord-10033 | 7021 | 7021.0 | 70.21 |
| ord-10034 | 7158 | 7158.0 | 71.58 |
| ord-10035 | 7295 | 7295.0 | 72.95 |
| ord-10036 | 7432 | 7432.0 | 74.32 |
| ord-10037 | 7569 | 7569.0 | 75.69 |
| ord-10038 | 7706 | 7706.0 | 77.06 |
| ord-10039 | 7843 | 7843.0 | 78.43 |
| ord-10040 | 7980 | 7980.0 | 79.80 |
| ord-10041 | 8117 | 8117.0 | 81.17 |
| ord-10042 | 8254 | 8254.0 | 82.54 |
| ord-10043 | 8391 | 8391.0 | 83.91 |
| ord-10044 | 8528 | 8528.0 | 85.28 |
| ord-10045 | 8665 | 8665.0 | 86.65 |
| ord-10046 | 8802 | 8802.0 | 88.02 |
| ord-10047 | 8939 | 8939.0 | 89.39 |
| ord-10048 | 9076 | 9076.0 | 90.76 |
| ord-10049 | 9213 | 9213.0 | 92.13 |
| ord-10050 | 9350 | 9350.0 | 93.50 |
| ord-10051 | 9487 | 9487.0 | 94.87 |
| ord-10052 | 9624 | 9624.0 | 96.24 |
| ord-10053 | 9761 | 9761.0 | 97.61 |
| ord-10054 | 9898 | 9898.0 | 98.98 |
| ord-10055 | 10035 | 10035.0 | 100.35 |
| ord-10056 | 10172 | 10172.0 | 101.72 |
| ord-10057 | 10309 | 10309.0 | 103.09 |
| ord-10058 | 10446 | 10446.0 | 104.46 |
| ord-10059 | 10583 | 10583.0 | 105.83 |
| ord-10060 | 10720 | 10720.0 | 107.20 |
| ord-10061 | 10857 | 10857.0 | 108.57 |
| ord-10062 | 10994 | 10994.0 | 109.94 |
| ord-10063 | 11131 | 11131.0 | 111.31 |
| ord-10064 | 11268 | 11268.0 | 112.68 |
| ord-10065 | 11405 | 11405.0 | 114.05 |
| ord-10066 | 11542 | 11542.0 | 115.42 |
| ord-10067 | 11679 | 11679.0 | 116.79 |
| ord-10068 | 11816 | 11816.0 | 118.16 |
| ord-10069 | 11953 | 11953.0 | 119.53 |
| ord-10070 | 12090 | 12090.0 | 120.90 |
| ord-10071 | 12227 | 12227.0 | 122.27 |
| ord-10072 | 12364 | 12364.0 | 123.64 |
| ord-10073 | 12501 | 12501.0 | 125.01 |
| ord-10074 | 12638 | 12638.0 | 126.38 |
| ord-10075 | 12775 | 12775.0 | 127.75 |
| ord-10076 | 12912 | 12912.0 | 129.12 |
| ord-10077 | 13049 | 13049.0 | 130.49 |
| ord-10078 | 13186 | 13186.0 | 131.86 |
| ord-10079 | 13323 | 13323.0 | 133.23 |

Refunds use the same arithmetic on `refund_cents` -> `refund_usd`.

| ref id | amount_cents | wrong_float_as_dollars | amount_usd |
| --- | ---: | ---: | ---: |
| ref-10000 | 500 | 500.0 | 5.00 |
| ref-10001 | 637 | 637.0 | 6.37 |
| ref-10002 | 774 | 774.0 | 7.74 |
| ref-10003 | 911 | 911.0 | 9.11 |
| ref-10004 | 1048 | 1048.0 | 10.48 |
| ref-10005 | 1185 | 1185.0 | 11.85 |
| ref-10006 | 1322 | 1322.0 | 13.22 |
| ref-10007 | 1459 | 1459.0 | 14.59 |
| ref-10008 | 1596 | 1596.0 | 15.96 |
| ref-10009 | 1733 | 1733.0 | 17.33 |
| ref-10010 | 1870 | 1870.0 | 18.70 |
| ref-10011 | 2007 | 2007.0 | 20.07 |
| ref-10012 | 2144 | 2144.0 | 21.44 |
| ref-10013 | 2281 | 2281.0 | 22.81 |
| ref-10014 | 2418 | 2418.0 | 24.18 |
| ref-10015 | 2555 | 2555.0 | 25.55 |
| ref-10016 | 2692 | 2692.0 | 26.92 |
| ref-10017 | 2829 | 2829.0 | 28.29 |
| ref-10018 | 2966 | 2966.0 | 29.66 |
| ref-10019 | 3103 | 3103.0 | 31.03 |
| ref-10020 | 3240 | 3240.0 | 32.40 |
| ref-10021 | 3377 | 3377.0 | 33.77 |
| ref-10022 | 3514 | 3514.0 | 35.14 |
| ref-10023 | 3651 | 3651.0 | 36.51 |
| ref-10024 | 3788 | 3788.0 | 37.88 |
| ref-10025 | 3925 | 3925.0 | 39.25 |
| ref-10026 | 4062 | 4062.0 | 40.62 |
| ref-10027 | 4199 | 4199.0 | 41.99 |
| ref-10028 | 4336 | 4336.0 | 43.36 |
| ref-10029 | 4473 | 4473.0 | 44.73 |
| ref-10030 | 4610 | 4610.0 | 46.10 |
| ref-10031 | 4747 | 4747.0 | 47.47 |
| ref-10032 | 4884 | 4884.0 | 48.84 |
| ref-10033 | 5021 | 5021.0 | 50.21 |
| ref-10034 | 5158 | 5158.0 | 51.58 |
| ref-10035 | 5295 | 5295.0 | 52.95 |
| ref-10036 | 5432 | 5432.0 | 54.32 |
| ref-10037 | 5569 | 5569.0 | 55.69 |
| ref-10038 | 5706 | 5706.0 | 57.06 |
| ref-10039 | 5843 | 5843.0 | 58.43 |
