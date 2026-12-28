-- grain: one row per order
with orders as (
    select * from {{ ref('stg_orders') }}
),

order_totals as (
    select
        order_id,
        count(*)            as line_count,
        sum(quantity)       as units,
        sum(line_revenue)   as revenue,
        sum(line_cost)      as cost
    from {{ ref('int_order_lines') }}
    group by order_id                        -- lines → orders, BEFORE the join
)

select
    orders.order_id,
    orders.customer_id,
    orders.order_date,
    orders.ordered_at,
    orders.status,
    orders.channel,
    coalesce(order_totals.line_count, 0)   as line_count,
    coalesce(order_totals.units, 0)        as units,
    coalesce(order_totals.revenue, 0)      as revenue,
    coalesce(order_totals.revenue - order_totals.cost, 0) as margin,
    orders.status = 'completed'            as is_completed
from orders
left join order_totals on orders.order_id = order_totals.order_id
