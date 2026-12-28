with source as (
    select * from {{ source('shop', 'order_items') }}
)

select
    order_id,
    line_no,
    product_id,
    quantity,
    cast(discount_pct as decimal(4, 2))  as discount_pct
from source
