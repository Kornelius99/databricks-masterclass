-- total revenue in the fact table must equal total revenue of all order lines
with fact as (
    select sum(revenue) as revenue from {{ ref('fct_orders') }}
),

lines as (
    select sum(line_revenue) as revenue from {{ ref('int_order_lines') }}
)

select fact.revenue as fact_revenue, lines.revenue as lines_revenue
from fact cross join lines
where abs(fact.revenue - lines.revenue) > 0.01
