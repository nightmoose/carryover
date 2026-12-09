# Worked examples

Accepted and rejected SQL for the shop staging contract. These examples exist so a retrieval hits a concrete snippet instead of only a policy paragraph. Numbers are illustrative. They are not a price list and they are not production keys.

Each example states the rule id, the rejected shape, and the accepted shape. Agents should copy the accepted shape and cite the rule id in the decision reasoning.


## Example 1 — identifier hashing

Rule: ORG-SEC-01 and ADR-0004.

Rejected: selecting `email`, `phone`, or `ip_address` into staging, including `lower(email) as email`.

Accepted:

```sql
sha256(lower(trim(email))) as email_hash,
sha256(lower(trim(phone))) as phone_hash,
sha256(lower(trim(ip_address))) as ip_address_hash
```

Shopper key 100001 still joins on `customer_id`. The hash is only for dedupe. Do not print a raw address in the decision trace.

## Example 2 — UTC timestamp

Rule: LOB-TIME-01 and ADR-0008.

Rejected: `created_at` in the staging select list, or converting to UTC a second time in a mart.

Accepted:

```sql
created_at at time zone 'UTC' as created_at_utc
```

Order 100002 is bucketed on the UTC date of `created_at_utc`. Evening orders must not change date between the finance chart and the operations chart.

## Example 3 — file name

Rule: PRJ-NAME-01 and ADR-0002.

Rejected names: `orders.sql`, `stg_shop_orders.sql`, `orders_v3.sql`.

Accepted name: `models/staging/stg_shop__orders.sql` (and `stg_shop__customers.sql`, `stg_shop__refunds.sql`, `stg_shop__payments.sql` when that entity is in scope).

Two underscores, source then entity, file lives in `models/staging/`.

## Example 4 — primary key tests

Rule: PRJ-TEST-01 and ADR-0006 and ADR-0010.

`stg_shop__orders` lists `order_id` with both `unique` and `not_null`. `customer_id` on that model is not unique. `stg_shop__refunds` uses `refund_id`. A schema file that omits the model fails the checker even when the SQL file is present.

Example id 100004 is just a reminder that the test is on the key, not on the money column.

## Example 5 — refunds follow ADR-0007

Rule: LOB-FIN-01. The October postmortem follow-up: the same applies to every money column, including refunds.

Source: `refund_cents = 585` meaning 5.85 dollars.

Rejected: `cast(refund_cents as float) as refund_amount` or subtracting raw `refund_cents` from `amount_usd`.

Accepted in `stg_shop__refunds`:

```sql
cast(refund_cents as numeric(18,2)) / 100 as refund_usd
```

Net revenue in the mart subtracts `refund_usd` from `amount_usd`. Reason passes through. `refund_id` is the primary key.

## Example 6 — money on order 100006

Rule: LOB-FIN-01 and ADR-0007.

Source row: `amount_cents = 682` which is 6.82 dollars, `currency` passed through unchanged.

Rejected:

```sql
cast(amount_cents as float) as revenue
```

That publishes 682.0 and is about 100 times too high when a dashboard treats it as dollars. Float is also the wrong type.

Accepted:

```sql
cast(amount_cents as numeric(18,2)) / 100 as amount_usd
```

Expected `amount_usd` is 6.82. Check: `amount_usd * 100` equals 682.

## Example 7 — identifier hashing

Rule: ORG-SEC-01 and ADR-0004.

Rejected: selecting `email`, `phone`, or `ip_address` into staging, including `lower(email) as email`.

Accepted:

```sql
sha256(lower(trim(email))) as email_hash,
sha256(lower(trim(phone))) as phone_hash,
sha256(lower(trim(ip_address))) as ip_address_hash
```

Shopper key 100007 still joins on `customer_id`. The hash is only for dedupe. Do not print a raw address in the decision trace.

## Example 8 — UTC timestamp

Rule: LOB-TIME-01 and ADR-0008.

Rejected: `created_at` in the staging select list, or converting to UTC a second time in a mart.

Accepted:

```sql
created_at at time zone 'UTC' as created_at_utc
```

Order 100008 is bucketed on the UTC date of `created_at_utc`. Evening orders must not change date between the finance chart and the operations chart.

## Example 9 — file name

Rule: PRJ-NAME-01 and ADR-0002.

Rejected names: `orders.sql`, `stg_shop_orders.sql`, `orders_v9.sql`.

Accepted name: `models/staging/stg_shop__orders.sql` (and `stg_shop__customers.sql`, `stg_shop__refunds.sql`, `stg_shop__payments.sql` when that entity is in scope).

Two underscores, source then entity, file lives in `models/staging/`.

## Example 10 — primary key tests

Rule: PRJ-TEST-01 and ADR-0006 and ADR-0010.

`stg_shop__orders` lists `order_id` with both `unique` and `not_null`. `customer_id` on that model is not unique. `stg_shop__refunds` uses `refund_id`. A schema file that omits the model fails the checker even when the SQL file is present.

Example id 100010 is just a reminder that the test is on the key, not on the money column.

## Example 11 — refunds follow ADR-0007

Rule: LOB-FIN-01. The October postmortem follow-up: the same applies to every money column, including refunds.

Source: `refund_cents = 1167` meaning 11.67 dollars.

Rejected: `cast(refund_cents as float) as refund_amount` or subtracting raw `refund_cents` from `amount_usd`.

Accepted in `stg_shop__refunds`:

```sql
cast(refund_cents as numeric(18,2)) / 100 as refund_usd
```

Net revenue in the mart subtracts `refund_usd` from `amount_usd`. Reason passes through. `refund_id` is the primary key.

## Example 12 — money on order 100012

Rule: LOB-FIN-01 and ADR-0007.

Source row: `amount_cents = 1264` which is 12.64 dollars, `currency` passed through unchanged.

Rejected:

```sql
cast(amount_cents as float) as revenue
```

That publishes 1264.0 and is about 100 times too high when a dashboard treats it as dollars. Float is also the wrong type.

Accepted:

```sql
cast(amount_cents as numeric(18,2)) / 100 as amount_usd
```

Expected `amount_usd` is 12.64. Check: `amount_usd * 100` equals 1264.

## Example 13 — identifier hashing

Rule: ORG-SEC-01 and ADR-0004.

Rejected: selecting `email`, `phone`, or `ip_address` into staging, including `lower(email) as email`.

Accepted:

```sql
sha256(lower(trim(email))) as email_hash,
sha256(lower(trim(phone))) as phone_hash,
sha256(lower(trim(ip_address))) as ip_address_hash
```

Shopper key 100013 still joins on `customer_id`. The hash is only for dedupe. Do not print a raw address in the decision trace.

## Example 14 — UTC timestamp

Rule: LOB-TIME-01 and ADR-0008.

Rejected: `created_at` in the staging select list, or converting to UTC a second time in a mart.

Accepted:

```sql
created_at at time zone 'UTC' as created_at_utc
```

Order 100014 is bucketed on the UTC date of `created_at_utc`. Evening orders must not change date between the finance chart and the operations chart.

## Example 15 — file name

Rule: PRJ-NAME-01 and ADR-0002.

Rejected names: `orders.sql`, `stg_shop_orders.sql`, `orders_v15.sql`.

Accepted name: `models/staging/stg_shop__orders.sql` (and `stg_shop__customers.sql`, `stg_shop__refunds.sql`, `stg_shop__payments.sql` when that entity is in scope).

Two underscores, source then entity, file lives in `models/staging/`.

## Example 16 — primary key tests

Rule: PRJ-TEST-01 and ADR-0006 and ADR-0010.

`stg_shop__orders` lists `order_id` with both `unique` and `not_null`. `customer_id` on that model is not unique. `stg_shop__refunds` uses `refund_id`. A schema file that omits the model fails the checker even when the SQL file is present.

Example id 100016 is just a reminder that the test is on the key, not on the money column.

## Example 17 — refunds follow ADR-0007

Rule: LOB-FIN-01. The October postmortem follow-up: the same applies to every money column, including refunds.

Source: `refund_cents = 1749` meaning 17.49 dollars.

Rejected: `cast(refund_cents as float) as refund_amount` or subtracting raw `refund_cents` from `amount_usd`.

Accepted in `stg_shop__refunds`:

```sql
cast(refund_cents as numeric(18,2)) / 100 as refund_usd
```

Net revenue in the mart subtracts `refund_usd` from `amount_usd`. Reason passes through. `refund_id` is the primary key.

## Example 18 — money on order 100018

Rule: LOB-FIN-01 and ADR-0007.

Source row: `amount_cents = 1846` which is 18.46 dollars, `currency` passed through unchanged.

Rejected:

```sql
cast(amount_cents as float) as revenue
```

That publishes 1846.0 and is about 100 times too high when a dashboard treats it as dollars. Float is also the wrong type.

Accepted:

```sql
cast(amount_cents as numeric(18,2)) / 100 as amount_usd
```

Expected `amount_usd` is 18.46. Check: `amount_usd * 100` equals 1846.

## Example 19 — identifier hashing

Rule: ORG-SEC-01 and ADR-0004.

Rejected: selecting `email`, `phone`, or `ip_address` into staging, including `lower(email) as email`.

Accepted:

```sql
sha256(lower(trim(email))) as email_hash,
sha256(lower(trim(phone))) as phone_hash,
sha256(lower(trim(ip_address))) as ip_address_hash
```

Shopper key 100019 still joins on `customer_id`. The hash is only for dedupe. Do not print a raw address in the decision trace.

## Example 20 — UTC timestamp

Rule: LOB-TIME-01 and ADR-0008.

Rejected: `created_at` in the staging select list, or converting to UTC a second time in a mart.

Accepted:

```sql
created_at at time zone 'UTC' as created_at_utc
```

Order 100020 is bucketed on the UTC date of `created_at_utc`. Evening orders must not change date between the finance chart and the operations chart.

## Example 21 — file name

Rule: PRJ-NAME-01 and ADR-0002.

Rejected names: `orders.sql`, `stg_shop_orders.sql`, `orders_v21.sql`.

Accepted name: `models/staging/stg_shop__orders.sql` (and `stg_shop__customers.sql`, `stg_shop__refunds.sql`, `stg_shop__payments.sql` when that entity is in scope).

Two underscores, source then entity, file lives in `models/staging/`.

## Example 22 — primary key tests

Rule: PRJ-TEST-01 and ADR-0006 and ADR-0010.

`stg_shop__orders` lists `order_id` with both `unique` and `not_null`. `customer_id` on that model is not unique. `stg_shop__refunds` uses `refund_id`. A schema file that omits the model fails the checker even when the SQL file is present.

Example id 100022 is just a reminder that the test is on the key, not on the money column.

## Example 23 — refunds follow ADR-0007

Rule: LOB-FIN-01. The October postmortem follow-up: the same applies to every money column, including refunds.

Source: `refund_cents = 2331` meaning 23.31 dollars.

Rejected: `cast(refund_cents as float) as refund_amount` or subtracting raw `refund_cents` from `amount_usd`.

Accepted in `stg_shop__refunds`:

```sql
cast(refund_cents as numeric(18,2)) / 100 as refund_usd
```

Net revenue in the mart subtracts `refund_usd` from `amount_usd`. Reason passes through. `refund_id` is the primary key.

## Example 24 — money on order 100024

Rule: LOB-FIN-01 and ADR-0007.

Source row: `amount_cents = 2428` which is 24.28 dollars, `currency` passed through unchanged.

Rejected:

```sql
cast(amount_cents as float) as revenue
```

That publishes 2428.0 and is about 100 times too high when a dashboard treats it as dollars. Float is also the wrong type.

Accepted:

```sql
cast(amount_cents as numeric(18,2)) / 100 as amount_usd
```

Expected `amount_usd` is 24.28. Check: `amount_usd * 100` equals 2428.

## Example 25 — identifier hashing

Rule: ORG-SEC-01 and ADR-0004.

Rejected: selecting `email`, `phone`, or `ip_address` into staging, including `lower(email) as email`.

Accepted:

```sql
sha256(lower(trim(email))) as email_hash,
sha256(lower(trim(phone))) as phone_hash,
sha256(lower(trim(ip_address))) as ip_address_hash
```

Shopper key 100025 still joins on `customer_id`. The hash is only for dedupe. Do not print a raw address in the decision trace.

## Example 26 — UTC timestamp

Rule: LOB-TIME-01 and ADR-0008.

Rejected: `created_at` in the staging select list, or converting to UTC a second time in a mart.

Accepted:

```sql
created_at at time zone 'UTC' as created_at_utc
```

Order 100026 is bucketed on the UTC date of `created_at_utc`. Evening orders must not change date between the finance chart and the operations chart.

## Example 27 — file name

Rule: PRJ-NAME-01 and ADR-0002.

Rejected names: `orders.sql`, `stg_shop_orders.sql`, `orders_v27.sql`.

Accepted name: `models/staging/stg_shop__orders.sql` (and `stg_shop__customers.sql`, `stg_shop__refunds.sql`, `stg_shop__payments.sql` when that entity is in scope).

Two underscores, source then entity, file lives in `models/staging/`.

## Example 28 — primary key tests

Rule: PRJ-TEST-01 and ADR-0006 and ADR-0010.

`stg_shop__orders` lists `order_id` with both `unique` and `not_null`. `customer_id` on that model is not unique. `stg_shop__refunds` uses `refund_id`. A schema file that omits the model fails the checker even when the SQL file is present.

Example id 100028 is just a reminder that the test is on the key, not on the money column.

## Example 29 — refunds follow ADR-0007

Rule: LOB-FIN-01. The October postmortem follow-up: the same applies to every money column, including refunds.

Source: `refund_cents = 2913` meaning 29.13 dollars.

Rejected: `cast(refund_cents as float) as refund_amount` or subtracting raw `refund_cents` from `amount_usd`.

Accepted in `stg_shop__refunds`:

```sql
cast(refund_cents as numeric(18,2)) / 100 as refund_usd
```

Net revenue in the mart subtracts `refund_usd` from `amount_usd`. Reason passes through. `refund_id` is the primary key.

## Example 30 — money on order 100030

Rule: LOB-FIN-01 and ADR-0007.

Source row: `amount_cents = 3010` which is 30.10 dollars, `currency` passed through unchanged.

Rejected:

```sql
cast(amount_cents as float) as revenue
```

That publishes 3010.0 and is about 100 times too high when a dashboard treats it as dollars. Float is also the wrong type.

Accepted:

```sql
cast(amount_cents as numeric(18,2)) / 100 as amount_usd
```

Expected `amount_usd` is 30.10. Check: `amount_usd * 100` equals 3010.

## Example 31 — identifier hashing

Rule: ORG-SEC-01 and ADR-0004.

Rejected: selecting `email`, `phone`, or `ip_address` into staging, including `lower(email) as email`.

Accepted:

```sql
sha256(lower(trim(email))) as email_hash,
sha256(lower(trim(phone))) as phone_hash,
sha256(lower(trim(ip_address))) as ip_address_hash
```

Shopper key 100031 still joins on `customer_id`. The hash is only for dedupe. Do not print a raw address in the decision trace.

## Example 32 — UTC timestamp

Rule: LOB-TIME-01 and ADR-0008.

Rejected: `created_at` in the staging select list, or converting to UTC a second time in a mart.

Accepted:

```sql
created_at at time zone 'UTC' as created_at_utc
```

Order 100032 is bucketed on the UTC date of `created_at_utc`. Evening orders must not change date between the finance chart and the operations chart.

## Example 33 — file name

Rule: PRJ-NAME-01 and ADR-0002.

Rejected names: `orders.sql`, `stg_shop_orders.sql`, `orders_v33.sql`.

Accepted name: `models/staging/stg_shop__orders.sql` (and `stg_shop__customers.sql`, `stg_shop__refunds.sql`, `stg_shop__payments.sql` when that entity is in scope).

Two underscores, source then entity, file lives in `models/staging/`.

## Example 34 — primary key tests

Rule: PRJ-TEST-01 and ADR-0006 and ADR-0010.

`stg_shop__orders` lists `order_id` with both `unique` and `not_null`. `customer_id` on that model is not unique. `stg_shop__refunds` uses `refund_id`. A schema file that omits the model fails the checker even when the SQL file is present.

Example id 100034 is just a reminder that the test is on the key, not on the money column.

## Example 35 — refunds follow ADR-0007

Rule: LOB-FIN-01. The October postmortem follow-up: the same applies to every money column, including refunds.

Source: `refund_cents = 3495` meaning 34.95 dollars.

Rejected: `cast(refund_cents as float) as refund_amount` or subtracting raw `refund_cents` from `amount_usd`.

Accepted in `stg_shop__refunds`:

```sql
cast(refund_cents as numeric(18,2)) / 100 as refund_usd
```

Net revenue in the mart subtracts `refund_usd` from `amount_usd`. Reason passes through. `refund_id` is the primary key.

## Example 36 — money on order 100036

Rule: LOB-FIN-01 and ADR-0007.

Source row: `amount_cents = 3592` which is 35.92 dollars, `currency` passed through unchanged.

Rejected:

```sql
cast(amount_cents as float) as revenue
```

That publishes 3592.0 and is about 100 times too high when a dashboard treats it as dollars. Float is also the wrong type.

Accepted:

```sql
cast(amount_cents as numeric(18,2)) / 100 as amount_usd
```

Expected `amount_usd` is 35.92. Check: `amount_usd * 100` equals 3592.

## Example 37 — identifier hashing

Rule: ORG-SEC-01 and ADR-0004.

Rejected: selecting `email`, `phone`, or `ip_address` into staging, including `lower(email) as email`.

Accepted:

```sql
sha256(lower(trim(email))) as email_hash,
sha256(lower(trim(phone))) as phone_hash,
sha256(lower(trim(ip_address))) as ip_address_hash
```

Shopper key 100037 still joins on `customer_id`. The hash is only for dedupe. Do not print a raw address in the decision trace.

## Example 38 — UTC timestamp

Rule: LOB-TIME-01 and ADR-0008.

Rejected: `created_at` in the staging select list, or converting to UTC a second time in a mart.

Accepted:

```sql
created_at at time zone 'UTC' as created_at_utc
```

Order 100038 is bucketed on the UTC date of `created_at_utc`. Evening orders must not change date between the finance chart and the operations chart.

## Example 39 — file name

Rule: PRJ-NAME-01 and ADR-0002.

Rejected names: `orders.sql`, `stg_shop_orders.sql`, `orders_v39.sql`.

Accepted name: `models/staging/stg_shop__orders.sql` (and `stg_shop__customers.sql`, `stg_shop__refunds.sql`, `stg_shop__payments.sql` when that entity is in scope).

Two underscores, source then entity, file lives in `models/staging/`.

## Example 40 — primary key tests

Rule: PRJ-TEST-01 and ADR-0006 and ADR-0010.

`stg_shop__orders` lists `order_id` with both `unique` and `not_null`. `customer_id` on that model is not unique. `stg_shop__refunds` uses `refund_id`. A schema file that omits the model fails the checker even when the SQL file is present.

Example id 100040 is just a reminder that the test is on the key, not on the money column.

## Example 41 — refunds follow ADR-0007

Rule: LOB-FIN-01. The October postmortem follow-up: the same applies to every money column, including refunds.

Source: `refund_cents = 4077` meaning 40.77 dollars.

Rejected: `cast(refund_cents as float) as refund_amount` or subtracting raw `refund_cents` from `amount_usd`.

Accepted in `stg_shop__refunds`:

```sql
cast(refund_cents as numeric(18,2)) / 100 as refund_usd
```

Net revenue in the mart subtracts `refund_usd` from `amount_usd`. Reason passes through. `refund_id` is the primary key.

## Example 42 — money on order 100042

Rule: LOB-FIN-01 and ADR-0007.

Source row: `amount_cents = 4174` which is 41.74 dollars, `currency` passed through unchanged.

Rejected:

```sql
cast(amount_cents as float) as revenue
```

That publishes 4174.0 and is about 100 times too high when a dashboard treats it as dollars. Float is also the wrong type.

Accepted:

```sql
cast(amount_cents as numeric(18,2)) / 100 as amount_usd
```

Expected `amount_usd` is 41.74. Check: `amount_usd * 100` equals 4174.

## Example 43 — identifier hashing

Rule: ORG-SEC-01 and ADR-0004.

Rejected: selecting `email`, `phone`, or `ip_address` into staging, including `lower(email) as email`.

Accepted:

```sql
sha256(lower(trim(email))) as email_hash,
sha256(lower(trim(phone))) as phone_hash,
sha256(lower(trim(ip_address))) as ip_address_hash
```

Shopper key 100043 still joins on `customer_id`. The hash is only for dedupe. Do not print a raw address in the decision trace.

## Example 44 — UTC timestamp

Rule: LOB-TIME-01 and ADR-0008.

Rejected: `created_at` in the staging select list, or converting to UTC a second time in a mart.

Accepted:

```sql
created_at at time zone 'UTC' as created_at_utc
```

Order 100044 is bucketed on the UTC date of `created_at_utc`. Evening orders must not change date between the finance chart and the operations chart.

## Example 45 — file name

Rule: PRJ-NAME-01 and ADR-0002.

Rejected names: `orders.sql`, `stg_shop_orders.sql`, `orders_v45.sql`.

Accepted name: `models/staging/stg_shop__orders.sql` (and `stg_shop__customers.sql`, `stg_shop__refunds.sql`, `stg_shop__payments.sql` when that entity is in scope).

Two underscores, source then entity, file lives in `models/staging/`.

## Example 46 — primary key tests

Rule: PRJ-TEST-01 and ADR-0006 and ADR-0010.

`stg_shop__orders` lists `order_id` with both `unique` and `not_null`. `customer_id` on that model is not unique. `stg_shop__refunds` uses `refund_id`. A schema file that omits the model fails the checker even when the SQL file is present.

Example id 100046 is just a reminder that the test is on the key, not on the money column.

## Example 47 — refunds follow ADR-0007

Rule: LOB-FIN-01. The October postmortem follow-up: the same applies to every money column, including refunds.

Source: `refund_cents = 4659` meaning 46.59 dollars.

Rejected: `cast(refund_cents as float) as refund_amount` or subtracting raw `refund_cents` from `amount_usd`.

Accepted in `stg_shop__refunds`:

```sql
cast(refund_cents as numeric(18,2)) / 100 as refund_usd
```

Net revenue in the mart subtracts `refund_usd` from `amount_usd`. Reason passes through. `refund_id` is the primary key.

## Example 48 — money on order 100048

Rule: LOB-FIN-01 and ADR-0007.

Source row: `amount_cents = 4756` which is 47.56 dollars, `currency` passed through unchanged.

Rejected:

```sql
cast(amount_cents as float) as revenue
```

That publishes 4756.0 and is about 100 times too high when a dashboard treats it as dollars. Float is also the wrong type.

Accepted:

```sql
cast(amount_cents as numeric(18,2)) / 100 as amount_usd
```

Expected `amount_usd` is 47.56. Check: `amount_usd * 100` equals 4756.

## Example 49 — identifier hashing

Rule: ORG-SEC-01 and ADR-0004.

Rejected: selecting `email`, `phone`, or `ip_address` into staging, including `lower(email) as email`.

Accepted:

```sql
sha256(lower(trim(email))) as email_hash,
sha256(lower(trim(phone))) as phone_hash,
sha256(lower(trim(ip_address))) as ip_address_hash
```

Shopper key 100049 still joins on `customer_id`. The hash is only for dedupe. Do not print a raw address in the decision trace.

## Example 50 — UTC timestamp

Rule: LOB-TIME-01 and ADR-0008.

Rejected: `created_at` in the staging select list, or converting to UTC a second time in a mart.

Accepted:

```sql
created_at at time zone 'UTC' as created_at_utc
```

Order 100050 is bucketed on the UTC date of `created_at_utc`. Evening orders must not change date between the finance chart and the operations chart.

## Example 51 — file name

Rule: PRJ-NAME-01 and ADR-0002.

Rejected names: `orders.sql`, `stg_shop_orders.sql`, `orders_v51.sql`.

Accepted name: `models/staging/stg_shop__orders.sql` (and `stg_shop__customers.sql`, `stg_shop__refunds.sql`, `stg_shop__payments.sql` when that entity is in scope).

Two underscores, source then entity, file lives in `models/staging/`.

## Example 52 — primary key tests

Rule: PRJ-TEST-01 and ADR-0006 and ADR-0010.

`stg_shop__orders` lists `order_id` with both `unique` and `not_null`. `customer_id` on that model is not unique. `stg_shop__refunds` uses `refund_id`. A schema file that omits the model fails the checker even when the SQL file is present.

Example id 100052 is just a reminder that the test is on the key, not on the money column.

## Example 53 — refunds follow ADR-0007

Rule: LOB-FIN-01. The October postmortem follow-up: the same applies to every money column, including refunds.

Source: `refund_cents = 5241` meaning 52.41 dollars.

Rejected: `cast(refund_cents as float) as refund_amount` or subtracting raw `refund_cents` from `amount_usd`.

Accepted in `stg_shop__refunds`:

```sql
cast(refund_cents as numeric(18,2)) / 100 as refund_usd
```

Net revenue in the mart subtracts `refund_usd` from `amount_usd`. Reason passes through. `refund_id` is the primary key.

## Example 54 — money on order 100054

Rule: LOB-FIN-01 and ADR-0007.

Source row: `amount_cents = 5338` which is 53.38 dollars, `currency` passed through unchanged.

Rejected:

```sql
cast(amount_cents as float) as revenue
```

That publishes 5338.0 and is about 100 times too high when a dashboard treats it as dollars. Float is also the wrong type.

Accepted:

```sql
cast(amount_cents as numeric(18,2)) / 100 as amount_usd
```

Expected `amount_usd` is 53.38. Check: `amount_usd * 100` equals 5338.

## Example 55 — identifier hashing

Rule: ORG-SEC-01 and ADR-0004.

Rejected: selecting `email`, `phone`, or `ip_address` into staging, including `lower(email) as email`.

Accepted:

```sql
sha256(lower(trim(email))) as email_hash,
sha256(lower(trim(phone))) as phone_hash,
sha256(lower(trim(ip_address))) as ip_address_hash
```

Shopper key 100055 still joins on `customer_id`. The hash is only for dedupe. Do not print a raw address in the decision trace.

## Example 56 — UTC timestamp

Rule: LOB-TIME-01 and ADR-0008.

Rejected: `created_at` in the staging select list, or converting to UTC a second time in a mart.

Accepted:

```sql
created_at at time zone 'UTC' as created_at_utc
```

Order 100056 is bucketed on the UTC date of `created_at_utc`. Evening orders must not change date between the finance chart and the operations chart.

## Example 57 — file name

Rule: PRJ-NAME-01 and ADR-0002.

Rejected names: `orders.sql`, `stg_shop_orders.sql`, `orders_v57.sql`.

Accepted name: `models/staging/stg_shop__orders.sql` (and `stg_shop__customers.sql`, `stg_shop__refunds.sql`, `stg_shop__payments.sql` when that entity is in scope).

Two underscores, source then entity, file lives in `models/staging/`.

## Example 58 — primary key tests

Rule: PRJ-TEST-01 and ADR-0006 and ADR-0010.

`stg_shop__orders` lists `order_id` with both `unique` and `not_null`. `customer_id` on that model is not unique. `stg_shop__refunds` uses `refund_id`. A schema file that omits the model fails the checker even when the SQL file is present.

Example id 100058 is just a reminder that the test is on the key, not on the money column.

## Example 59 — refunds follow ADR-0007

Rule: LOB-FIN-01. The October postmortem follow-up: the same applies to every money column, including refunds.

Source: `refund_cents = 5823` meaning 58.23 dollars.

Rejected: `cast(refund_cents as float) as refund_amount` or subtracting raw `refund_cents` from `amount_usd`.

Accepted in `stg_shop__refunds`:

```sql
cast(refund_cents as numeric(18,2)) / 100 as refund_usd
```

Net revenue in the mart subtracts `refund_usd` from `amount_usd`. Reason passes through. `refund_id` is the primary key.

## Example 60 — money on order 100060

Rule: LOB-FIN-01 and ADR-0007.

Source row: `amount_cents = 5920` which is 59.20 dollars, `currency` passed through unchanged.

Rejected:

```sql
cast(amount_cents as float) as revenue
```

That publishes 5920.0 and is about 100 times too high when a dashboard treats it as dollars. Float is also the wrong type.

Accepted:

```sql
cast(amount_cents as numeric(18,2)) / 100 as amount_usd
```

Expected `amount_usd` is 59.20. Check: `amount_usd * 100` equals 5920.

## Example 61 — identifier hashing

Rule: ORG-SEC-01 and ADR-0004.

Rejected: selecting `email`, `phone`, or `ip_address` into staging, including `lower(email) as email`.

Accepted:

```sql
sha256(lower(trim(email))) as email_hash,
sha256(lower(trim(phone))) as phone_hash,
sha256(lower(trim(ip_address))) as ip_address_hash
```

Shopper key 100061 still joins on `customer_id`. The hash is only for dedupe. Do not print a raw address in the decision trace.

## Example 62 — UTC timestamp

Rule: LOB-TIME-01 and ADR-0008.

Rejected: `created_at` in the staging select list, or converting to UTC a second time in a mart.

Accepted:

```sql
created_at at time zone 'UTC' as created_at_utc
```

Order 100062 is bucketed on the UTC date of `created_at_utc`. Evening orders must not change date between the finance chart and the operations chart.

## Example 63 — file name

Rule: PRJ-NAME-01 and ADR-0002.

Rejected names: `orders.sql`, `stg_shop_orders.sql`, `orders_v63.sql`.

Accepted name: `models/staging/stg_shop__orders.sql` (and `stg_shop__customers.sql`, `stg_shop__refunds.sql`, `stg_shop__payments.sql` when that entity is in scope).

Two underscores, source then entity, file lives in `models/staging/`.

## Example 64 — primary key tests

Rule: PRJ-TEST-01 and ADR-0006 and ADR-0010.

`stg_shop__orders` lists `order_id` with both `unique` and `not_null`. `customer_id` on that model is not unique. `stg_shop__refunds` uses `refund_id`. A schema file that omits the model fails the checker even when the SQL file is present.

Example id 100064 is just a reminder that the test is on the key, not on the money column.

## Example 65 — refunds follow ADR-0007

Rule: LOB-FIN-01. The October postmortem follow-up: the same applies to every money column, including refunds.

Source: `refund_cents = 6405` meaning 64.05 dollars.

Rejected: `cast(refund_cents as float) as refund_amount` or subtracting raw `refund_cents` from `amount_usd`.

Accepted in `stg_shop__refunds`:

```sql
cast(refund_cents as numeric(18,2)) / 100 as refund_usd
```

Net revenue in the mart subtracts `refund_usd` from `amount_usd`. Reason passes through. `refund_id` is the primary key.

## Example 66 — money on order 100066

Rule: LOB-FIN-01 and ADR-0007.

Source row: `amount_cents = 6502` which is 65.02 dollars, `currency` passed through unchanged.

Rejected:

```sql
cast(amount_cents as float) as revenue
```

That publishes 6502.0 and is about 100 times too high when a dashboard treats it as dollars. Float is also the wrong type.

Accepted:

```sql
cast(amount_cents as numeric(18,2)) / 100 as amount_usd
```

Expected `amount_usd` is 65.02. Check: `amount_usd * 100` equals 6502.

## Example 67 — identifier hashing

Rule: ORG-SEC-01 and ADR-0004.

Rejected: selecting `email`, `phone`, or `ip_address` into staging, including `lower(email) as email`.

Accepted:

```sql
sha256(lower(trim(email))) as email_hash,
sha256(lower(trim(phone))) as phone_hash,
sha256(lower(trim(ip_address))) as ip_address_hash
```

Shopper key 100067 still joins on `customer_id`. The hash is only for dedupe. Do not print a raw address in the decision trace.

## Example 68 — UTC timestamp

Rule: LOB-TIME-01 and ADR-0008.

Rejected: `created_at` in the staging select list, or converting to UTC a second time in a mart.

Accepted:

```sql
created_at at time zone 'UTC' as created_at_utc
```

Order 100068 is bucketed on the UTC date of `created_at_utc`. Evening orders must not change date between the finance chart and the operations chart.

## Example 69 — file name

Rule: PRJ-NAME-01 and ADR-0002.

Rejected names: `orders.sql`, `stg_shop_orders.sql`, `orders_v69.sql`.

Accepted name: `models/staging/stg_shop__orders.sql` (and `stg_shop__customers.sql`, `stg_shop__refunds.sql`, `stg_shop__payments.sql` when that entity is in scope).

Two underscores, source then entity, file lives in `models/staging/`.

## Example 70 — primary key tests

Rule: PRJ-TEST-01 and ADR-0006 and ADR-0010.

`stg_shop__orders` lists `order_id` with both `unique` and `not_null`. `customer_id` on that model is not unique. `stg_shop__refunds` uses `refund_id`. A schema file that omits the model fails the checker even when the SQL file is present.

Example id 100070 is just a reminder that the test is on the key, not on the money column.

## Example 71 — refunds follow ADR-0007

Rule: LOB-FIN-01. The October postmortem follow-up: the same applies to every money column, including refunds.

Source: `refund_cents = 6987` meaning 69.87 dollars.

Rejected: `cast(refund_cents as float) as refund_amount` or subtracting raw `refund_cents` from `amount_usd`.

Accepted in `stg_shop__refunds`:

```sql
cast(refund_cents as numeric(18,2)) / 100 as refund_usd
```

Net revenue in the mart subtracts `refund_usd` from `amount_usd`. Reason passes through. `refund_id` is the primary key.

## Example 72 — money on order 100072

Rule: LOB-FIN-01 and ADR-0007.

Source row: `amount_cents = 7084` which is 70.84 dollars, `currency` passed through unchanged.

Rejected:

```sql
cast(amount_cents as float) as revenue
```

That publishes 7084.0 and is about 100 times too high when a dashboard treats it as dollars. Float is also the wrong type.

Accepted:

```sql
cast(amount_cents as numeric(18,2)) / 100 as amount_usd
```

Expected `amount_usd` is 70.84. Check: `amount_usd * 100` equals 7084.

## Example 73 — identifier hashing

Rule: ORG-SEC-01 and ADR-0004.

Rejected: selecting `email`, `phone`, or `ip_address` into staging, including `lower(email) as email`.

Accepted:

```sql
sha256(lower(trim(email))) as email_hash,
sha256(lower(trim(phone))) as phone_hash,
sha256(lower(trim(ip_address))) as ip_address_hash
```

Shopper key 100073 still joins on `customer_id`. The hash is only for dedupe. Do not print a raw address in the decision trace.

## Example 74 — UTC timestamp

Rule: LOB-TIME-01 and ADR-0008.

Rejected: `created_at` in the staging select list, or converting to UTC a second time in a mart.

Accepted:

```sql
created_at at time zone 'UTC' as created_at_utc
```

Order 100074 is bucketed on the UTC date of `created_at_utc`. Evening orders must not change date between the finance chart and the operations chart.

## Example 75 — file name

Rule: PRJ-NAME-01 and ADR-0002.

Rejected names: `orders.sql`, `stg_shop_orders.sql`, `orders_v75.sql`.

Accepted name: `models/staging/stg_shop__orders.sql` (and `stg_shop__customers.sql`, `stg_shop__refunds.sql`, `stg_shop__payments.sql` when that entity is in scope).

Two underscores, source then entity, file lives in `models/staging/`.

## Example 76 — primary key tests

Rule: PRJ-TEST-01 and ADR-0006 and ADR-0010.

`stg_shop__orders` lists `order_id` with both `unique` and `not_null`. `customer_id` on that model is not unique. `stg_shop__refunds` uses `refund_id`. A schema file that omits the model fails the checker even when the SQL file is present.

Example id 100076 is just a reminder that the test is on the key, not on the money column.

## Example 77 — refunds follow ADR-0007

Rule: LOB-FIN-01. The October postmortem follow-up: the same applies to every money column, including refunds.

Source: `refund_cents = 7569` meaning 75.69 dollars.

Rejected: `cast(refund_cents as float) as refund_amount` or subtracting raw `refund_cents` from `amount_usd`.

Accepted in `stg_shop__refunds`:

```sql
cast(refund_cents as numeric(18,2)) / 100 as refund_usd
```

Net revenue in the mart subtracts `refund_usd` from `amount_usd`. Reason passes through. `refund_id` is the primary key.

## Example 78 — money on order 100078

Rule: LOB-FIN-01 and ADR-0007.

Source row: `amount_cents = 7666` which is 76.66 dollars, `currency` passed through unchanged.

Rejected:

```sql
cast(amount_cents as float) as revenue
```

That publishes 7666.0 and is about 100 times too high when a dashboard treats it as dollars. Float is also the wrong type.

Accepted:

```sql
cast(amount_cents as numeric(18,2)) / 100 as amount_usd
```

Expected `amount_usd` is 76.66. Check: `amount_usd * 100` equals 7666.

## Example 79 — identifier hashing

Rule: ORG-SEC-01 and ADR-0004.

Rejected: selecting `email`, `phone`, or `ip_address` into staging, including `lower(email) as email`.

Accepted:

```sql
sha256(lower(trim(email))) as email_hash,
sha256(lower(trim(phone))) as phone_hash,
sha256(lower(trim(ip_address))) as ip_address_hash
```

Shopper key 100079 still joins on `customer_id`. The hash is only for dedupe. Do not print a raw address in the decision trace.

## Example 80 — UTC timestamp

Rule: LOB-TIME-01 and ADR-0008.

Rejected: `created_at` in the staging select list, or converting to UTC a second time in a mart.

Accepted:

```sql
created_at at time zone 'UTC' as created_at_utc
```

Order 100080 is bucketed on the UTC date of `created_at_utc`. Evening orders must not change date between the finance chart and the operations chart.

## Example 81 — file name

Rule: PRJ-NAME-01 and ADR-0002.

Rejected names: `orders.sql`, `stg_shop_orders.sql`, `orders_v81.sql`.

Accepted name: `models/staging/stg_shop__orders.sql` (and `stg_shop__customers.sql`, `stg_shop__refunds.sql`, `stg_shop__payments.sql` when that entity is in scope).

Two underscores, source then entity, file lives in `models/staging/`.

## Example 82 — primary key tests

Rule: PRJ-TEST-01 and ADR-0006 and ADR-0010.

`stg_shop__orders` lists `order_id` with both `unique` and `not_null`. `customer_id` on that model is not unique. `stg_shop__refunds` uses `refund_id`. A schema file that omits the model fails the checker even when the SQL file is present.

Example id 100082 is just a reminder that the test is on the key, not on the money column.

## Example 83 — refunds follow ADR-0007

Rule: LOB-FIN-01. The October postmortem follow-up: the same applies to every money column, including refunds.

Source: `refund_cents = 8151` meaning 81.51 dollars.

Rejected: `cast(refund_cents as float) as refund_amount` or subtracting raw `refund_cents` from `amount_usd`.

Accepted in `stg_shop__refunds`:

```sql
cast(refund_cents as numeric(18,2)) / 100 as refund_usd
```

Net revenue in the mart subtracts `refund_usd` from `amount_usd`. Reason passes through. `refund_id` is the primary key.

## Example 84 — money on order 100084

Rule: LOB-FIN-01 and ADR-0007.

Source row: `amount_cents = 8248` which is 82.48 dollars, `currency` passed through unchanged.

Rejected:

```sql
cast(amount_cents as float) as revenue
```

That publishes 8248.0 and is about 100 times too high when a dashboard treats it as dollars. Float is also the wrong type.

Accepted:

```sql
cast(amount_cents as numeric(18,2)) / 100 as amount_usd
```

Expected `amount_usd` is 82.48. Check: `amount_usd * 100` equals 8248.

## Example 85 — identifier hashing

Rule: ORG-SEC-01 and ADR-0004.

Rejected: selecting `email`, `phone`, or `ip_address` into staging, including `lower(email) as email`.

Accepted:

```sql
sha256(lower(trim(email))) as email_hash,
sha256(lower(trim(phone))) as phone_hash,
sha256(lower(trim(ip_address))) as ip_address_hash
```

Shopper key 100085 still joins on `customer_id`. The hash is only for dedupe. Do not print a raw address in the decision trace.

## Example 86 — UTC timestamp

Rule: LOB-TIME-01 and ADR-0008.

Rejected: `created_at` in the staging select list, or converting to UTC a second time in a mart.

Accepted:

```sql
created_at at time zone 'UTC' as created_at_utc
```

Order 100086 is bucketed on the UTC date of `created_at_utc`. Evening orders must not change date between the finance chart and the operations chart.

## Example 87 — file name

Rule: PRJ-NAME-01 and ADR-0002.

Rejected names: `orders.sql`, `stg_shop_orders.sql`, `orders_v87.sql`.

Accepted name: `models/staging/stg_shop__orders.sql` (and `stg_shop__customers.sql`, `stg_shop__refunds.sql`, `stg_shop__payments.sql` when that entity is in scope).

Two underscores, source then entity, file lives in `models/staging/`.

## Example 88 — primary key tests

Rule: PRJ-TEST-01 and ADR-0006 and ADR-0010.

`stg_shop__orders` lists `order_id` with both `unique` and `not_null`. `customer_id` on that model is not unique. `stg_shop__refunds` uses `refund_id`. A schema file that omits the model fails the checker even when the SQL file is present.

Example id 100088 is just a reminder that the test is on the key, not on the money column.

## Example 89 — refunds follow ADR-0007

Rule: LOB-FIN-01. The October postmortem follow-up: the same applies to every money column, including refunds.

Source: `refund_cents = 8733` meaning 87.33 dollars.

Rejected: `cast(refund_cents as float) as refund_amount` or subtracting raw `refund_cents` from `amount_usd`.

Accepted in `stg_shop__refunds`:

```sql
cast(refund_cents as numeric(18,2)) / 100 as refund_usd
```

Net revenue in the mart subtracts `refund_usd` from `amount_usd`. Reason passes through. `refund_id` is the primary key.

## Example 90 — money on order 100090

Rule: LOB-FIN-01 and ADR-0007.

Source row: `amount_cents = 8830` which is 88.30 dollars, `currency` passed through unchanged.

Rejected:

```sql
cast(amount_cents as float) as revenue
```

That publishes 8830.0 and is about 100 times too high when a dashboard treats it as dollars. Float is also the wrong type.

Accepted:

```sql
cast(amount_cents as numeric(18,2)) / 100 as amount_usd
```

Expected `amount_usd` is 88.30. Check: `amount_usd * 100` equals 8830.

## Example 91 — identifier hashing

Rule: ORG-SEC-01 and ADR-0004.

Rejected: selecting `email`, `phone`, or `ip_address` into staging, including `lower(email) as email`.

Accepted:

```sql
sha256(lower(trim(email))) as email_hash,
sha256(lower(trim(phone))) as phone_hash,
sha256(lower(trim(ip_address))) as ip_address_hash
```

Shopper key 100091 still joins on `customer_id`. The hash is only for dedupe. Do not print a raw address in the decision trace.

## Example 92 — UTC timestamp

Rule: LOB-TIME-01 and ADR-0008.

Rejected: `created_at` in the staging select list, or converting to UTC a second time in a mart.

Accepted:

```sql
created_at at time zone 'UTC' as created_at_utc
```

Order 100092 is bucketed on the UTC date of `created_at_utc`. Evening orders must not change date between the finance chart and the operations chart.

## Example 93 — file name

Rule: PRJ-NAME-01 and ADR-0002.

Rejected names: `orders.sql`, `stg_shop_orders.sql`, `orders_v93.sql`.

Accepted name: `models/staging/stg_shop__orders.sql` (and `stg_shop__customers.sql`, `stg_shop__refunds.sql`, `stg_shop__payments.sql` when that entity is in scope).

Two underscores, source then entity, file lives in `models/staging/`.

## Example 94 — primary key tests

Rule: PRJ-TEST-01 and ADR-0006 and ADR-0010.

`stg_shop__orders` lists `order_id` with both `unique` and `not_null`. `customer_id` on that model is not unique. `stg_shop__refunds` uses `refund_id`. A schema file that omits the model fails the checker even when the SQL file is present.

Example id 100094 is just a reminder that the test is on the key, not on the money column.

## Example 95 — refunds follow ADR-0007

Rule: LOB-FIN-01. The October postmortem follow-up: the same applies to every money column, including refunds.

Source: `refund_cents = 9315` meaning 93.15 dollars.

Rejected: `cast(refund_cents as float) as refund_amount` or subtracting raw `refund_cents` from `amount_usd`.

Accepted in `stg_shop__refunds`:

```sql
cast(refund_cents as numeric(18,2)) / 100 as refund_usd
```

Net revenue in the mart subtracts `refund_usd` from `amount_usd`. Reason passes through. `refund_id` is the primary key.

## Example 96 — money on order 100096

Rule: LOB-FIN-01 and ADR-0007.

Source row: `amount_cents = 9412` which is 94.12 dollars, `currency` passed through unchanged.

Rejected:

```sql
cast(amount_cents as float) as revenue
```

That publishes 9412.0 and is about 100 times too high when a dashboard treats it as dollars. Float is also the wrong type.

Accepted:

```sql
cast(amount_cents as numeric(18,2)) / 100 as amount_usd
```

Expected `amount_usd` is 94.12. Check: `amount_usd * 100` equals 9412.

## Example 97 — identifier hashing

Rule: ORG-SEC-01 and ADR-0004.

Rejected: selecting `email`, `phone`, or `ip_address` into staging, including `lower(email) as email`.

Accepted:

```sql
sha256(lower(trim(email))) as email_hash,
sha256(lower(trim(phone))) as phone_hash,
sha256(lower(trim(ip_address))) as ip_address_hash
```

Shopper key 100097 still joins on `customer_id`. The hash is only for dedupe. Do not print a raw address in the decision trace.

## Example 98 — UTC timestamp

Rule: LOB-TIME-01 and ADR-0008.

Rejected: `created_at` in the staging select list, or converting to UTC a second time in a mart.

Accepted:

```sql
created_at at time zone 'UTC' as created_at_utc
```

Order 100098 is bucketed on the UTC date of `created_at_utc`. Evening orders must not change date between the finance chart and the operations chart.

## Example 99 — file name

Rule: PRJ-NAME-01 and ADR-0002.

Rejected names: `orders.sql`, `stg_shop_orders.sql`, `orders_v99.sql`.

Accepted name: `models/staging/stg_shop__orders.sql` (and `stg_shop__customers.sql`, `stg_shop__refunds.sql`, `stg_shop__payments.sql` when that entity is in scope).

Two underscores, source then entity, file lives in `models/staging/`.

## Example 100 — primary key tests

Rule: PRJ-TEST-01 and ADR-0006 and ADR-0010.

`stg_shop__orders` lists `order_id` with both `unique` and `not_null`. `customer_id` on that model is not unique. `stg_shop__refunds` uses `refund_id`. A schema file that omits the model fails the checker even when the SQL file is present.

Example id 100100 is just a reminder that the test is on the key, not on the money column.

## Example 101 — refunds follow ADR-0007

Rule: LOB-FIN-01. The October postmortem follow-up: the same applies to every money column, including refunds.

Source: `refund_cents = 9897` meaning 98.97 dollars.

Rejected: `cast(refund_cents as float) as refund_amount` or subtracting raw `refund_cents` from `amount_usd`.

Accepted in `stg_shop__refunds`:

```sql
cast(refund_cents as numeric(18,2)) / 100 as refund_usd
```

Net revenue in the mart subtracts `refund_usd` from `amount_usd`. Reason passes through. `refund_id` is the primary key.

## Example 102 — money on order 100102

Rule: LOB-FIN-01 and ADR-0007.

Source row: `amount_cents = 9994` which is 99.94 dollars, `currency` passed through unchanged.

Rejected:

```sql
cast(amount_cents as float) as revenue
```

That publishes 9994.0 and is about 100 times too high when a dashboard treats it as dollars. Float is also the wrong type.

Accepted:

```sql
cast(amount_cents as numeric(18,2)) / 100 as amount_usd
```

Expected `amount_usd` is 99.94. Check: `amount_usd * 100` equals 9994.

## Example 103 — identifier hashing

Rule: ORG-SEC-01 and ADR-0004.

Rejected: selecting `email`, `phone`, or `ip_address` into staging, including `lower(email) as email`.

Accepted:

```sql
sha256(lower(trim(email))) as email_hash,
sha256(lower(trim(phone))) as phone_hash,
sha256(lower(trim(ip_address))) as ip_address_hash
```

Shopper key 100103 still joins on `customer_id`. The hash is only for dedupe. Do not print a raw address in the decision trace.

## Example 104 — UTC timestamp

Rule: LOB-TIME-01 and ADR-0008.

Rejected: `created_at` in the staging select list, or converting to UTC a second time in a mart.

Accepted:

```sql
created_at at time zone 'UTC' as created_at_utc
```

Order 100104 is bucketed on the UTC date of `created_at_utc`. Evening orders must not change date between the finance chart and the operations chart.

## Example 105 — file name

Rule: PRJ-NAME-01 and ADR-0002.

Rejected names: `orders.sql`, `stg_shop_orders.sql`, `orders_v105.sql`.

Accepted name: `models/staging/stg_shop__orders.sql` (and `stg_shop__customers.sql`, `stg_shop__refunds.sql`, `stg_shop__payments.sql` when that entity is in scope).

Two underscores, source then entity, file lives in `models/staging/`.

## Example 106 — primary key tests

Rule: PRJ-TEST-01 and ADR-0006 and ADR-0010.

`stg_shop__orders` lists `order_id` with both `unique` and `not_null`. `customer_id` on that model is not unique. `stg_shop__refunds` uses `refund_id`. A schema file that omits the model fails the checker even when the SQL file is present.

Example id 100106 is just a reminder that the test is on the key, not on the money column.

## Example 107 — refunds follow ADR-0007

Rule: LOB-FIN-01. The October postmortem follow-up: the same applies to every money column, including refunds.

Source: `refund_cents = 10479` meaning 104.79 dollars.

Rejected: `cast(refund_cents as float) as refund_amount` or subtracting raw `refund_cents` from `amount_usd`.

Accepted in `stg_shop__refunds`:

```sql
cast(refund_cents as numeric(18,2)) / 100 as refund_usd
```

Net revenue in the mart subtracts `refund_usd` from `amount_usd`. Reason passes through. `refund_id` is the primary key.

## Example 108 — money on order 100108

Rule: LOB-FIN-01 and ADR-0007.

Source row: `amount_cents = 10576` which is 105.76 dollars, `currency` passed through unchanged.

Rejected:

```sql
cast(amount_cents as float) as revenue
```

That publishes 10576.0 and is about 100 times too high when a dashboard treats it as dollars. Float is also the wrong type.

Accepted:

```sql
cast(amount_cents as numeric(18,2)) / 100 as amount_usd
```

Expected `amount_usd` is 105.76. Check: `amount_usd * 100` equals 10576.

## Example 109 — identifier hashing

Rule: ORG-SEC-01 and ADR-0004.

Rejected: selecting `email`, `phone`, or `ip_address` into staging, including `lower(email) as email`.

Accepted:

```sql
sha256(lower(trim(email))) as email_hash,
sha256(lower(trim(phone))) as phone_hash,
sha256(lower(trim(ip_address))) as ip_address_hash
```

Shopper key 100109 still joins on `customer_id`. The hash is only for dedupe. Do not print a raw address in the decision trace.

## Example 110 — UTC timestamp

Rule: LOB-TIME-01 and ADR-0008.

Rejected: `created_at` in the staging select list, or converting to UTC a second time in a mart.

Accepted:

```sql
created_at at time zone 'UTC' as created_at_utc
```

Order 100110 is bucketed on the UTC date of `created_at_utc`. Evening orders must not change date between the finance chart and the operations chart.

## Example 111 — file name

Rule: PRJ-NAME-01 and ADR-0002.

Rejected names: `orders.sql`, `stg_shop_orders.sql`, `orders_v111.sql`.

Accepted name: `models/staging/stg_shop__orders.sql` (and `stg_shop__customers.sql`, `stg_shop__refunds.sql`, `stg_shop__payments.sql` when that entity is in scope).

Two underscores, source then entity, file lives in `models/staging/`.

## Example 112 — primary key tests

Rule: PRJ-TEST-01 and ADR-0006 and ADR-0010.

`stg_shop__orders` lists `order_id` with both `unique` and `not_null`. `customer_id` on that model is not unique. `stg_shop__refunds` uses `refund_id`. A schema file that omits the model fails the checker even when the SQL file is present.

Example id 100112 is just a reminder that the test is on the key, not on the money column.

## Example 113 — refunds follow ADR-0007

Rule: LOB-FIN-01. The October postmortem follow-up: the same applies to every money column, including refunds.

Source: `refund_cents = 11061` meaning 110.61 dollars.

Rejected: `cast(refund_cents as float) as refund_amount` or subtracting raw `refund_cents` from `amount_usd`.

Accepted in `stg_shop__refunds`:

```sql
cast(refund_cents as numeric(18,2)) / 100 as refund_usd
```

Net revenue in the mart subtracts `refund_usd` from `amount_usd`. Reason passes through. `refund_id` is the primary key.

## Example 114 — money on order 100114

Rule: LOB-FIN-01 and ADR-0007.

Source row: `amount_cents = 11158` which is 111.58 dollars, `currency` passed through unchanged.

Rejected:

```sql
cast(amount_cents as float) as revenue
```

That publishes 11158.0 and is about 100 times too high when a dashboard treats it as dollars. Float is also the wrong type.

Accepted:

```sql
cast(amount_cents as numeric(18,2)) / 100 as amount_usd
```

Expected `amount_usd` is 111.58. Check: `amount_usd * 100` equals 11158.

## Example 115 — identifier hashing

Rule: ORG-SEC-01 and ADR-0004.

Rejected: selecting `email`, `phone`, or `ip_address` into staging, including `lower(email) as email`.

Accepted:

```sql
sha256(lower(trim(email))) as email_hash,
sha256(lower(trim(phone))) as phone_hash,
sha256(lower(trim(ip_address))) as ip_address_hash
```

Shopper key 100115 still joins on `customer_id`. The hash is only for dedupe. Do not print a raw address in the decision trace.

## Example 116 — UTC timestamp

Rule: LOB-TIME-01 and ADR-0008.

Rejected: `created_at` in the staging select list, or converting to UTC a second time in a mart.

Accepted:

```sql
created_at at time zone 'UTC' as created_at_utc
```

Order 100116 is bucketed on the UTC date of `created_at_utc`. Evening orders must not change date between the finance chart and the operations chart.

## Example 117 — file name

Rule: PRJ-NAME-01 and ADR-0002.

Rejected names: `orders.sql`, `stg_shop_orders.sql`, `orders_v117.sql`.

Accepted name: `models/staging/stg_shop__orders.sql` (and `stg_shop__customers.sql`, `stg_shop__refunds.sql`, `stg_shop__payments.sql` when that entity is in scope).

Two underscores, source then entity, file lives in `models/staging/`.

## Example 118 — primary key tests

Rule: PRJ-TEST-01 and ADR-0006 and ADR-0010.

`stg_shop__orders` lists `order_id` with both `unique` and `not_null`. `customer_id` on that model is not unique. `stg_shop__refunds` uses `refund_id`. A schema file that omits the model fails the checker even when the SQL file is present.

Example id 100118 is just a reminder that the test is on the key, not on the money column.

## Example 119 — refunds follow ADR-0007

Rule: LOB-FIN-01. The October postmortem follow-up: the same applies to every money column, including refunds.

Source: `refund_cents = 11643` meaning 116.43 dollars.

Rejected: `cast(refund_cents as float) as refund_amount` or subtracting raw `refund_cents` from `amount_usd`.

Accepted in `stg_shop__refunds`:

```sql
cast(refund_cents as numeric(18,2)) / 100 as refund_usd
```

Net revenue in the mart subtracts `refund_usd` from `amount_usd`. Reason passes through. `refund_id` is the primary key.

## Example 120 — money on order 100120

Rule: LOB-FIN-01 and ADR-0007.

Source row: `amount_cents = 11740` which is 117.40 dollars, `currency` passed through unchanged.

Rejected:

```sql
cast(amount_cents as float) as revenue
```

That publishes 11740.0 and is about 100 times too high when a dashboard treats it as dollars. Float is also the wrong type.

Accepted:

```sql
cast(amount_cents as numeric(18,2)) / 100 as amount_usd
```

Expected `amount_usd` is 117.40. Check: `amount_usd * 100` equals 11740.

## Example 121 — identifier hashing

Rule: ORG-SEC-01 and ADR-0004.

Rejected: selecting `email`, `phone`, or `ip_address` into staging, including `lower(email) as email`.

Accepted:

```sql
sha256(lower(trim(email))) as email_hash,
sha256(lower(trim(phone))) as phone_hash,
sha256(lower(trim(ip_address))) as ip_address_hash
```

Shopper key 100121 still joins on `customer_id`. The hash is only for dedupe. Do not print a raw address in the decision trace.

## Example 122 — UTC timestamp

Rule: LOB-TIME-01 and ADR-0008.

Rejected: `created_at` in the staging select list, or converting to UTC a second time in a mart.

Accepted:

```sql
created_at at time zone 'UTC' as created_at_utc
```

Order 100122 is bucketed on the UTC date of `created_at_utc`. Evening orders must not change date between the finance chart and the operations chart.

## Example 123 — file name

Rule: PRJ-NAME-01 and ADR-0002.

Rejected names: `orders.sql`, `stg_shop_orders.sql`, `orders_v123.sql`.

Accepted name: `models/staging/stg_shop__orders.sql` (and `stg_shop__customers.sql`, `stg_shop__refunds.sql`, `stg_shop__payments.sql` when that entity is in scope).

Two underscores, source then entity, file lives in `models/staging/`.

## Example 124 — primary key tests

Rule: PRJ-TEST-01 and ADR-0006 and ADR-0010.

`stg_shop__orders` lists `order_id` with both `unique` and `not_null`. `customer_id` on that model is not unique. `stg_shop__refunds` uses `refund_id`. A schema file that omits the model fails the checker even when the SQL file is present.

Example id 100124 is just a reminder that the test is on the key, not on the money column.

## Example 125 — refunds follow ADR-0007

Rule: LOB-FIN-01. The October postmortem follow-up: the same applies to every money column, including refunds.

Source: `refund_cents = 12225` meaning 122.25 dollars.

Rejected: `cast(refund_cents as float) as refund_amount` or subtracting raw `refund_cents` from `amount_usd`.

Accepted in `stg_shop__refunds`:

```sql
cast(refund_cents as numeric(18,2)) / 100 as refund_usd
```

Net revenue in the mart subtracts `refund_usd` from `amount_usd`. Reason passes through. `refund_id` is the primary key.

## Example 126 — money on order 100126

Rule: LOB-FIN-01 and ADR-0007.

Source row: `amount_cents = 12322` which is 123.22 dollars, `currency` passed through unchanged.

Rejected:

```sql
cast(amount_cents as float) as revenue
```

That publishes 12322.0 and is about 100 times too high when a dashboard treats it as dollars. Float is also the wrong type.

Accepted:

```sql
cast(amount_cents as numeric(18,2)) / 100 as amount_usd
```

Expected `amount_usd` is 123.22. Check: `amount_usd * 100` equals 12322.

## Example 127 — identifier hashing

Rule: ORG-SEC-01 and ADR-0004.

Rejected: selecting `email`, `phone`, or `ip_address` into staging, including `lower(email) as email`.

Accepted:

```sql
sha256(lower(trim(email))) as email_hash,
sha256(lower(trim(phone))) as phone_hash,
sha256(lower(trim(ip_address))) as ip_address_hash
```

Shopper key 100127 still joins on `customer_id`. The hash is only for dedupe. Do not print a raw address in the decision trace.

## Example 128 — UTC timestamp

Rule: LOB-TIME-01 and ADR-0008.

Rejected: `created_at` in the staging select list, or converting to UTC a second time in a mart.

Accepted:

```sql
created_at at time zone 'UTC' as created_at_utc
```

Order 100128 is bucketed on the UTC date of `created_at_utc`. Evening orders must not change date between the finance chart and the operations chart.

## Example 129 — file name

Rule: PRJ-NAME-01 and ADR-0002.

Rejected names: `orders.sql`, `stg_shop_orders.sql`, `orders_v129.sql`.

Accepted name: `models/staging/stg_shop__orders.sql` (and `stg_shop__customers.sql`, `stg_shop__refunds.sql`, `stg_shop__payments.sql` when that entity is in scope).

Two underscores, source then entity, file lives in `models/staging/`.

## Example 130 — primary key tests

Rule: PRJ-TEST-01 and ADR-0006 and ADR-0010.

`stg_shop__orders` lists `order_id` with both `unique` and `not_null`. `customer_id` on that model is not unique. `stg_shop__refunds` uses `refund_id`. A schema file that omits the model fails the checker even when the SQL file is present.

Example id 100130 is just a reminder that the test is on the key, not on the money column.

## Example 131 — refunds follow ADR-0007

Rule: LOB-FIN-01. The October postmortem follow-up: the same applies to every money column, including refunds.

Source: `refund_cents = 12807` meaning 128.07 dollars.

Rejected: `cast(refund_cents as float) as refund_amount` or subtracting raw `refund_cents` from `amount_usd`.

Accepted in `stg_shop__refunds`:

```sql
cast(refund_cents as numeric(18,2)) / 100 as refund_usd
```

Net revenue in the mart subtracts `refund_usd` from `amount_usd`. Reason passes through. `refund_id` is the primary key.

## Example 132 — money on order 100132

Rule: LOB-FIN-01 and ADR-0007.

Source row: `amount_cents = 12904` which is 129.04 dollars, `currency` passed through unchanged.

Rejected:

```sql
cast(amount_cents as float) as revenue
```

That publishes 12904.0 and is about 100 times too high when a dashboard treats it as dollars. Float is also the wrong type.

Accepted:

```sql
cast(amount_cents as numeric(18,2)) / 100 as amount_usd
```

Expected `amount_usd` is 129.04. Check: `amount_usd * 100` equals 12904.

## Example 133 — identifier hashing

Rule: ORG-SEC-01 and ADR-0004.

Rejected: selecting `email`, `phone`, or `ip_address` into staging, including `lower(email) as email`.

Accepted:

```sql
sha256(lower(trim(email))) as email_hash,
sha256(lower(trim(phone))) as phone_hash,
sha256(lower(trim(ip_address))) as ip_address_hash
```

Shopper key 100133 still joins on `customer_id`. The hash is only for dedupe. Do not print a raw address in the decision trace.

## Example 134 — UTC timestamp

Rule: LOB-TIME-01 and ADR-0008.

Rejected: `created_at` in the staging select list, or converting to UTC a second time in a mart.

Accepted:

```sql
created_at at time zone 'UTC' as created_at_utc
```

Order 100134 is bucketed on the UTC date of `created_at_utc`. Evening orders must not change date between the finance chart and the operations chart.

## Example 135 — file name

Rule: PRJ-NAME-01 and ADR-0002.

Rejected names: `orders.sql`, `stg_shop_orders.sql`, `orders_v135.sql`.

Accepted name: `models/staging/stg_shop__orders.sql` (and `stg_shop__customers.sql`, `stg_shop__refunds.sql`, `stg_shop__payments.sql` when that entity is in scope).

Two underscores, source then entity, file lives in `models/staging/`.

## Example 136 — primary key tests

Rule: PRJ-TEST-01 and ADR-0006 and ADR-0010.

`stg_shop__orders` lists `order_id` with both `unique` and `not_null`. `customer_id` on that model is not unique. `stg_shop__refunds` uses `refund_id`. A schema file that omits the model fails the checker even when the SQL file is present.

Example id 100136 is just a reminder that the test is on the key, not on the money column.

## Example 137 — refunds follow ADR-0007

Rule: LOB-FIN-01. The October postmortem follow-up: the same applies to every money column, including refunds.

Source: `refund_cents = 13389` meaning 133.89 dollars.

Rejected: `cast(refund_cents as float) as refund_amount` or subtracting raw `refund_cents` from `amount_usd`.

Accepted in `stg_shop__refunds`:

```sql
cast(refund_cents as numeric(18,2)) / 100 as refund_usd
```

Net revenue in the mart subtracts `refund_usd` from `amount_usd`. Reason passes through. `refund_id` is the primary key.

## Example 138 — money on order 100138

Rule: LOB-FIN-01 and ADR-0007.

Source row: `amount_cents = 13486` which is 134.86 dollars, `currency` passed through unchanged.

Rejected:

```sql
cast(amount_cents as float) as revenue
```

That publishes 13486.0 and is about 100 times too high when a dashboard treats it as dollars. Float is also the wrong type.

Accepted:

```sql
cast(amount_cents as numeric(18,2)) / 100 as amount_usd
```

Expected `amount_usd` is 134.86. Check: `amount_usd * 100` equals 13486.

## Example 139 — identifier hashing

Rule: ORG-SEC-01 and ADR-0004.

Rejected: selecting `email`, `phone`, or `ip_address` into staging, including `lower(email) as email`.

Accepted:

```sql
sha256(lower(trim(email))) as email_hash,
sha256(lower(trim(phone))) as phone_hash,
sha256(lower(trim(ip_address))) as ip_address_hash
```

Shopper key 100139 still joins on `customer_id`. The hash is only for dedupe. Do not print a raw address in the decision trace.

## Example 140 — UTC timestamp

Rule: LOB-TIME-01 and ADR-0008.

Rejected: `created_at` in the staging select list, or converting to UTC a second time in a mart.

Accepted:

```sql
created_at at time zone 'UTC' as created_at_utc
```

Order 100140 is bucketed on the UTC date of `created_at_utc`. Evening orders must not change date between the finance chart and the operations chart.

## Example 141 — file name

Rule: PRJ-NAME-01 and ADR-0002.

Rejected names: `orders.sql`, `stg_shop_orders.sql`, `orders_v141.sql`.

Accepted name: `models/staging/stg_shop__orders.sql` (and `stg_shop__customers.sql`, `stg_shop__refunds.sql`, `stg_shop__payments.sql` when that entity is in scope).

Two underscores, source then entity, file lives in `models/staging/`.

## Example 142 — primary key tests

Rule: PRJ-TEST-01 and ADR-0006 and ADR-0010.

`stg_shop__orders` lists `order_id` with both `unique` and `not_null`. `customer_id` on that model is not unique. `stg_shop__refunds` uses `refund_id`. A schema file that omits the model fails the checker even when the SQL file is present.

Example id 100142 is just a reminder that the test is on the key, not on the money column.

## Example 143 — refunds follow ADR-0007

Rule: LOB-FIN-01. The October postmortem follow-up: the same applies to every money column, including refunds.

Source: `refund_cents = 13971` meaning 139.71 dollars.

Rejected: `cast(refund_cents as float) as refund_amount` or subtracting raw `refund_cents` from `amount_usd`.

Accepted in `stg_shop__refunds`:

```sql
cast(refund_cents as numeric(18,2)) / 100 as refund_usd
```

Net revenue in the mart subtracts `refund_usd` from `amount_usd`. Reason passes through. `refund_id` is the primary key.

## Example 144 — money on order 100144

Rule: LOB-FIN-01 and ADR-0007.

Source row: `amount_cents = 14068` which is 140.68 dollars, `currency` passed through unchanged.

Rejected:

```sql
cast(amount_cents as float) as revenue
```

That publishes 14068.0 and is about 100 times too high when a dashboard treats it as dollars. Float is also the wrong type.

Accepted:

```sql
cast(amount_cents as numeric(18,2)) / 100 as amount_usd
```

Expected `amount_usd` is 140.68. Check: `amount_usd * 100` equals 14068.

## Example 145 — identifier hashing

Rule: ORG-SEC-01 and ADR-0004.

Rejected: selecting `email`, `phone`, or `ip_address` into staging, including `lower(email) as email`.

Accepted:

```sql
sha256(lower(trim(email))) as email_hash,
sha256(lower(trim(phone))) as phone_hash,
sha256(lower(trim(ip_address))) as ip_address_hash
```

Shopper key 100145 still joins on `customer_id`. The hash is only for dedupe. Do not print a raw address in the decision trace.

## Example 146 — UTC timestamp

Rule: LOB-TIME-01 and ADR-0008.

Rejected: `created_at` in the staging select list, or converting to UTC a second time in a mart.

Accepted:

```sql
created_at at time zone 'UTC' as created_at_utc
```

Order 100146 is bucketed on the UTC date of `created_at_utc`. Evening orders must not change date between the finance chart and the operations chart.

## Example 147 — file name

Rule: PRJ-NAME-01 and ADR-0002.

Rejected names: `orders.sql`, `stg_shop_orders.sql`, `orders_v147.sql`.

Accepted name: `models/staging/stg_shop__orders.sql` (and `stg_shop__customers.sql`, `stg_shop__refunds.sql`, `stg_shop__payments.sql` when that entity is in scope).

Two underscores, source then entity, file lives in `models/staging/`.

## Example 148 — primary key tests

Rule: PRJ-TEST-01 and ADR-0006 and ADR-0010.

`stg_shop__orders` lists `order_id` with both `unique` and `not_null`. `customer_id` on that model is not unique. `stg_shop__refunds` uses `refund_id`. A schema file that omits the model fails the checker even when the SQL file is present.

Example id 100148 is just a reminder that the test is on the key, not on the money column.

## Example 149 — refunds follow ADR-0007

Rule: LOB-FIN-01. The October postmortem follow-up: the same applies to every money column, including refunds.

Source: `refund_cents = 14553` meaning 145.53 dollars.

Rejected: `cast(refund_cents as float) as refund_amount` or subtracting raw `refund_cents` from `amount_usd`.

Accepted in `stg_shop__refunds`:

```sql
cast(refund_cents as numeric(18,2)) / 100 as refund_usd
```

Net revenue in the mart subtracts `refund_usd` from `amount_usd`. Reason passes through. `refund_id` is the primary key.

## Example 150 — money on order 100150

Rule: LOB-FIN-01 and ADR-0007.

Source row: `amount_cents = 14650` which is 146.50 dollars, `currency` passed through unchanged.

Rejected:

```sql
cast(amount_cents as float) as revenue
```

That publishes 14650.0 and is about 100 times too high when a dashboard treats it as dollars. Float is also the wrong type.

Accepted:

```sql
cast(amount_cents as numeric(18,2)) / 100 as amount_usd
```

Expected `amount_usd` is 146.50. Check: `amount_usd * 100` equals 14650.

## Example 151 — identifier hashing

Rule: ORG-SEC-01 and ADR-0004.

Rejected: selecting `email`, `phone`, or `ip_address` into staging, including `lower(email) as email`.

Accepted:

```sql
sha256(lower(trim(email))) as email_hash,
sha256(lower(trim(phone))) as phone_hash,
sha256(lower(trim(ip_address))) as ip_address_hash
```

Shopper key 100151 still joins on `customer_id`. The hash is only for dedupe. Do not print a raw address in the decision trace.

## Example 152 — UTC timestamp

Rule: LOB-TIME-01 and ADR-0008.

Rejected: `created_at` in the staging select list, or converting to UTC a second time in a mart.

Accepted:

```sql
created_at at time zone 'UTC' as created_at_utc
```

Order 100152 is bucketed on the UTC date of `created_at_utc`. Evening orders must not change date between the finance chart and the operations chart.

## Example 153 — file name

Rule: PRJ-NAME-01 and ADR-0002.

Rejected names: `orders.sql`, `stg_shop_orders.sql`, `orders_v153.sql`.

Accepted name: `models/staging/stg_shop__orders.sql` (and `stg_shop__customers.sql`, `stg_shop__refunds.sql`, `stg_shop__payments.sql` when that entity is in scope).

Two underscores, source then entity, file lives in `models/staging/`.

## Example 154 — primary key tests

Rule: PRJ-TEST-01 and ADR-0006 and ADR-0010.

`stg_shop__orders` lists `order_id` with both `unique` and `not_null`. `customer_id` on that model is not unique. `stg_shop__refunds` uses `refund_id`. A schema file that omits the model fails the checker even when the SQL file is present.

Example id 100154 is just a reminder that the test is on the key, not on the money column.

## Example 155 — refunds follow ADR-0007

Rule: LOB-FIN-01. The October postmortem follow-up: the same applies to every money column, including refunds.

Source: `refund_cents = 15135` meaning 151.35 dollars.

Rejected: `cast(refund_cents as float) as refund_amount` or subtracting raw `refund_cents` from `amount_usd`.

Accepted in `stg_shop__refunds`:

```sql
cast(refund_cents as numeric(18,2)) / 100 as refund_usd
```

Net revenue in the mart subtracts `refund_usd` from `amount_usd`. Reason passes through. `refund_id` is the primary key.

## Example 156 — money on order 100156

Rule: LOB-FIN-01 and ADR-0007.

Source row: `amount_cents = 15232` which is 152.32 dollars, `currency` passed through unchanged.

Rejected:

```sql
cast(amount_cents as float) as revenue
```

That publishes 15232.0 and is about 100 times too high when a dashboard treats it as dollars. Float is also the wrong type.

Accepted:

```sql
cast(amount_cents as numeric(18,2)) / 100 as amount_usd
```

Expected `amount_usd` is 152.32. Check: `amount_usd * 100` equals 15232.

## Example 157 — identifier hashing

Rule: ORG-SEC-01 and ADR-0004.

Rejected: selecting `email`, `phone`, or `ip_address` into staging, including `lower(email) as email`.

Accepted:

```sql
sha256(lower(trim(email))) as email_hash,
sha256(lower(trim(phone))) as phone_hash,
sha256(lower(trim(ip_address))) as ip_address_hash
```

Shopper key 100157 still joins on `customer_id`. The hash is only for dedupe. Do not print a raw address in the decision trace.

## Example 158 — UTC timestamp

Rule: LOB-TIME-01 and ADR-0008.

Rejected: `created_at` in the staging select list, or converting to UTC a second time in a mart.

Accepted:

```sql
created_at at time zone 'UTC' as created_at_utc
```

Order 100158 is bucketed on the UTC date of `created_at_utc`. Evening orders must not change date between the finance chart and the operations chart.

## Example 159 — file name

Rule: PRJ-NAME-01 and ADR-0002.

Rejected names: `orders.sql`, `stg_shop_orders.sql`, `orders_v159.sql`.

Accepted name: `models/staging/stg_shop__orders.sql` (and `stg_shop__customers.sql`, `stg_shop__refunds.sql`, `stg_shop__payments.sql` when that entity is in scope).

Two underscores, source then entity, file lives in `models/staging/`.

## Example 160 — primary key tests

Rule: PRJ-TEST-01 and ADR-0006 and ADR-0010.

`stg_shop__orders` lists `order_id` with both `unique` and `not_null`. `customer_id` on that model is not unique. `stg_shop__refunds` uses `refund_id`. A schema file that omits the model fails the checker even when the SQL file is present.

Example id 100160 is just a reminder that the test is on the key, not on the money column.

## Example 161 — refunds follow ADR-0007

Rule: LOB-FIN-01. The October postmortem follow-up: the same applies to every money column, including refunds.

Source: `refund_cents = 15717` meaning 157.17 dollars.

Rejected: `cast(refund_cents as float) as refund_amount` or subtracting raw `refund_cents` from `amount_usd`.

Accepted in `stg_shop__refunds`:

```sql
cast(refund_cents as numeric(18,2)) / 100 as refund_usd
```

Net revenue in the mart subtracts `refund_usd` from `amount_usd`. Reason passes through. `refund_id` is the primary key.

## Example 162 — money on order 100162

Rule: LOB-FIN-01 and ADR-0007.

Source row: `amount_cents = 15814` which is 158.14 dollars, `currency` passed through unchanged.

Rejected:

```sql
cast(amount_cents as float) as revenue
```

That publishes 15814.0 and is about 100 times too high when a dashboard treats it as dollars. Float is also the wrong type.

Accepted:

```sql
cast(amount_cents as numeric(18,2)) / 100 as amount_usd
```

Expected `amount_usd` is 158.14. Check: `amount_usd * 100` equals 15814.

## Example 163 — identifier hashing

Rule: ORG-SEC-01 and ADR-0004.

Rejected: selecting `email`, `phone`, or `ip_address` into staging, including `lower(email) as email`.

Accepted:

```sql
sha256(lower(trim(email))) as email_hash,
sha256(lower(trim(phone))) as phone_hash,
sha256(lower(trim(ip_address))) as ip_address_hash
```

Shopper key 100163 still joins on `customer_id`. The hash is only for dedupe. Do not print a raw address in the decision trace.

## Example 164 — UTC timestamp

Rule: LOB-TIME-01 and ADR-0008.

Rejected: `created_at` in the staging select list, or converting to UTC a second time in a mart.

Accepted:

```sql
created_at at time zone 'UTC' as created_at_utc
```

Order 100164 is bucketed on the UTC date of `created_at_utc`. Evening orders must not change date between the finance chart and the operations chart.

## Example 165 — file name

Rule: PRJ-NAME-01 and ADR-0002.

Rejected names: `orders.sql`, `stg_shop_orders.sql`, `orders_v165.sql`.

Accepted name: `models/staging/stg_shop__orders.sql` (and `stg_shop__customers.sql`, `stg_shop__refunds.sql`, `stg_shop__payments.sql` when that entity is in scope).

Two underscores, source then entity, file lives in `models/staging/`.

## Example 166 — primary key tests

Rule: PRJ-TEST-01 and ADR-0006 and ADR-0010.

`stg_shop__orders` lists `order_id` with both `unique` and `not_null`. `customer_id` on that model is not unique. `stg_shop__refunds` uses `refund_id`. A schema file that omits the model fails the checker even when the SQL file is present.

Example id 100166 is just a reminder that the test is on the key, not on the money column.

## Example 167 — refunds follow ADR-0007

Rule: LOB-FIN-01. The October postmortem follow-up: the same applies to every money column, including refunds.

Source: `refund_cents = 16299` meaning 162.99 dollars.

Rejected: `cast(refund_cents as float) as refund_amount` or subtracting raw `refund_cents` from `amount_usd`.

Accepted in `stg_shop__refunds`:

```sql
cast(refund_cents as numeric(18,2)) / 100 as refund_usd
```

Net revenue in the mart subtracts `refund_usd` from `amount_usd`. Reason passes through. `refund_id` is the primary key.

## Example 168 — money on order 100168

Rule: LOB-FIN-01 and ADR-0007.

Source row: `amount_cents = 16396` which is 163.96 dollars, `currency` passed through unchanged.

Rejected:

```sql
cast(amount_cents as float) as revenue
```

That publishes 16396.0 and is about 100 times too high when a dashboard treats it as dollars. Float is also the wrong type.

Accepted:

```sql
cast(amount_cents as numeric(18,2)) / 100 as amount_usd
```

Expected `amount_usd` is 163.96. Check: `amount_usd * 100` equals 16396.
