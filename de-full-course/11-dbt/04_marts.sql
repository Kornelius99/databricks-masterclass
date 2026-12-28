-- dbt for Data Engineers · Module 4: Intermediate models and marts: facts, dimensions, grain, and a star schema
-- The code from the video, in the order it is shown.

-- ---- Use the star schema
select c.country,
       count(*)                as orders,
       sum(f.revenue)          as revenue,
       round(avg(f.revenue), 2) as avg_order_value
from main.fct_orders f
join main.dim_customers c on f.customer_id = c.customer_id
where f.is_completed
group by c.country
order by revenue desc;

-- ---- Customer tiers
select customer_tier,
       count(*)                       as customers,
       sum(lifetime_revenue)          as revenue,
       round(100.0 * sum(lifetime_revenue)
             / sum(sum(lifetime_revenue)) over (), 1) as pct_revenue
from main.dim_customers
group by customer_tier
order by revenue desc;

