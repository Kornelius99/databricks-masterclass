with source as (
    select * from {{ source('shop', 'web_events') }}
)

select
    event_id,
    customer_id,             -- null for anonymous visitors
    event_ts      as event_at,
    event_type
from source
