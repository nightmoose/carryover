-- Revenue staging for shop orders.
-- Bug: amount_cents is exposed as revenue and cast to float, so dashboards read cents as dollars.
select
    order_id,
    customer_id,
    cast(amount_cents as float) as revenue,
    currency,
    created_at at time zone 'UTC' as created_at_utc
from {{ source('shop', 'orders') }}
