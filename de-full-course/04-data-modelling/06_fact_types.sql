-- Data Modelling for Data Engineers · Module 5: transaction, periodic snapshot, accumulating snapshot and factless facts
-- The code from the video, in the order it is shown.

-- ---- Accumulating snapshot: one row per order
create table fct_order_lifecycle as
select order_id,
       min(event_ts) filter (where status = 'placed')    as placed_ts,
       min(event_ts) filter (where status = 'shipped')   as shipped_ts,
       min(event_ts) filter (where status = 'delivered') as delivered_ts,
       min(event_ts) filter (where status = 'cancelled') as cancelled_ts
from raw.order_events group by order_id;
select * from fct_order_lifecycle order by order_id limit 5;

-- ---- Process questions become easy
select count(*) as orders,
       count(shipped_ts) as shipped,
       count(delivered_ts) as delivered,
       round(avg(date_diff('hour', placed_ts, shipped_ts)), 1)    as avg_hours_to_ship,
       round(avg(date_diff('hour', shipped_ts, delivered_ts)), 1) as avg_hours_to_deliver
from fct_order_lifecycle;

-- ---- Periodic snapshot: open orders per day
select d.date, count(l.order_id) as open_orders
from dim_date d
left join fct_order_lifecycle l
  on l.placed_ts::date <= d.date
 and coalesce(l.delivered_ts, l.cancelled_ts, timestamp '9999-12-31')::date > d.date
where d.date between '2026-11-24' and '2026-11-30'
group by 1 order by 1;

