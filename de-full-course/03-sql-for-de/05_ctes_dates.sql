-- SQL for Data Engineering · Module 4: CTEs, subqueries, date functions and a calendar to find missing days
-- The code from the video, in the order it is shown.

-- ---- CTEs: name each step
with order_totals as (
    select order_id, sum(quantity * unit_price) as order_amount
    from raw.order_items group by order_id
),
valid as (
    select o.order_id, o.customer_id, t.order_amount
    from raw.orders o join order_totals t using (order_id)
    where o.status <> 'cancelled'
)
select count(*) as orders, round(avg(order_amount), 2) as avg_order, max(order_amount) as biggest
from valid;

-- ---- Date functions you need
select order_id, order_ts,
       order_ts::date                      as order_date,
       date_trunc('week', order_ts)::date  as week_start,
       dayname(order_ts)                   as weekday,
       datediff('hour', order_ts, loaded_at) as hours_to_load
from raw.orders
order by hours_to_load desc
limit 5;

-- ---- A calendar table finds missing days
with cal as (select unnest(generate_series(date '2026-11-01', date '2026-12-03', interval 1 day))::date as day),
     daily as (select order_ts::date as day, count(*) as orders from raw.orders group by 1)
select cal.day, coalesce(daily.orders, 0) as orders
from cal left join daily using (day)
where daily.orders is null;

