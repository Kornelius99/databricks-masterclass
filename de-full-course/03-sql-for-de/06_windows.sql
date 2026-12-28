-- SQL for Data Engineering · Module 5: window functions: ROW_NUMBER, RANK, running totals, LAG and LEAD
-- The code from the video, in the order it is shown.

-- ---- ROW_NUMBER: each customer's first order
select customer_id, order_id, order_ts
from (
    select *, row_number() over (partition by customer_id order by order_ts) as rn
    from raw.orders
)
where rn = 1
order by order_ts
limit 5;

-- ---- Running total and share of total
with daily as (
    select o.order_ts::date as day, sum(i.quantity * i.unit_price) as revenue
    from raw.orders o join raw.order_items i using (order_id)
    where o.status <> 'cancelled' group by 1
)
select day, revenue,
       sum(revenue) over (order by day)                           as running_total,
       round(100 * revenue / sum(revenue) over (), 2)             as pct_of_month,
       round(avg(revenue) over (order by day rows 6 preceding), 2) as avg_7d
from daily order by day limit 8;

-- ---- LAG / LEAD: compare with the previous row
select order_id, status, event_ts,
       lag(status) over w                                   as previous_status,
       datediff('hour', lag(event_ts) over w, event_ts)     as hours_since_previous
from raw.order_events
where order_id = 1001
window w as (partition by order_id order by event_ts);

-- ---- RANK vs DENSE_RANK vs ROW_NUMBER
select customer_id, count(*) as orders,
       row_number() over (order by count(*) desc, customer_id) as row_number,
       rank()       over (order by count(*) desc) as rank,
       dense_rank() over (order by count(*) desc) as dense_rank
from raw.orders group by customer_id
order by orders desc, customer_id limit 7;

