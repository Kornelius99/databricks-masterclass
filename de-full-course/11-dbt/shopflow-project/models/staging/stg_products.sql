with source as (
    select * from {{ source('shop', 'products') }}
)

select
    product_id,
    product_name,
    category,
    cast(unit_price as decimal(10, 2))  as unit_price,
    cast(unit_cost  as decimal(10, 2))  as unit_cost
from source
