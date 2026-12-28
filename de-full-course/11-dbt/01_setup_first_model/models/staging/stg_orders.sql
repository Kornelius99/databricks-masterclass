-- one model = one select statement. No CREATE, no INSERT.
select
    order_id,
    customer_id,
    order_ts                       as ordered_at,
    cast(order_ts as date)         as order_date,
    lower(status)                  as status,
    coalesce(channel, 'unknown')   as channel
from raw.orders
