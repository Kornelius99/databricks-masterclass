-- dbt for Data Engineers · Module 7: Snapshots: tracking history with SCD Type 2, and point-in-time joins
-- The code from the video, in the order it is shown.

-- ---- What a snapshot stores
select customer_id, country, segment,
       dbt_valid_from, dbt_valid_to
from main.customers_snapshot
order by customer_id
limit 4;

-- ---- History is kept
select count(*)                                   as total_rows,
       count(*) filter (where dbt_valid_to is null) as current_rows,
       count(*) filter (where dbt_valid_to is not null) as closed_versions,
       count(distinct customer_id)                as customers
from main.customers_snapshot;

-- ---- One customer's history
select customer_id, country, segment,
       dbt_valid_from, dbt_valid_to
from main.customers_snapshot
where customer_id = (select min(customer_id) from main.customers_snapshot
                     where dbt_valid_to is not null)
order by dbt_valid_from;

-- ---- Point-in-time join vs today's attributes
select h.segment,
       sum(f.revenue) filter (where h.is_current)        as revenue_by_current_segment,
       sum(f.revenue) filter (where f.ordered_at >= h.valid_from
                              and f.ordered_at <  h.valid_to) as revenue_at_order_time
from main.fct_orders f
join main.dim_customers_history h on f.customer_id = h.customer_id
where f.is_completed
group by h.segment
order by h.segment;

