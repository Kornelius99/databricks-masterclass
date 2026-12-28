-- grain: one row per customer
with customers as (
    select * from {{ ref('stg_customers') }}
),

customer_orders as (
    select
        customer_id,
        min(order_date)                              as first_order_date,
        max(order_date)                              as last_order_date,
        count(*) filter (where is_completed)         as completed_orders,
        coalesce(sum(revenue) filter (where is_completed), 0) as lifetime_revenue
    from {{ ref('fct_orders') }}
    group by customer_id
)

select
    customers.customer_id,
    customers.full_name,
    customers.email,
    customers.country,
    customers.segment,
    customers.signup_date,
    customer_orders.first_order_date,
    customer_orders.last_order_date,
    coalesce(customer_orders.completed_orders, 0) as completed_orders,
    coalesce(customer_orders.lifetime_revenue, 0) as lifetime_revenue,
    case
        when coalesce(customer_orders.lifetime_revenue, 0) >= 6000 then 'gold'   -- was 5000
        when coalesce(customer_orders.lifetime_revenue, 0) >= 2000 then 'silver'
        else 'bronze'
    end                                            as customer_tier
from customers
left join customer_orders on customers.customer_id = customer_orders.customer_id
