select
    customer_id,
    sha256(lower(trim(email))) as email_hash,
    sha256(lower(trim(phone))) as phone_hash,
    created_at at time zone 'UTC' as created_at_utc
from {{ source('shop', 'customers') }}
