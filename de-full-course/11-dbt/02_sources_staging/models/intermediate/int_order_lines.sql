-- one row per order line, with revenue calculated once, for every mart to reuse
with items as (
    select * from {{ ref('stg_order_items') }}
),

products as (
    select * from {{ ref('stg_products') }}
)

select
    items.order_id,
    items.line_no,
    items.product_id,
    products.category,
    items.quantity,
    products.unit_price,
    items.discount_pct,
    round(items.quantity * products.unit_price * (1 - items.discount_pct), 2) as line_revenue,
    items.quantity * products.unit_cost                                         as line_cost
from items
join products on items.product_id = products.product_id
