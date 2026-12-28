-- SQL for Data Engineering · Module 2: GROUP BY, HAVING, COUNT DISTINCT and conditional aggregation
-- The code from the video, in the order it is shown.

-- ---- Revenue per order line
select count(*)                          as lines,
       count(distinct order_id)          as orders,
       sum(quantity * unit_price)        as revenue
from raw.order_items;

-- ---- GROUP BY + HAVING
select p.category,
       count(distinct i.order_id)           as orders,
       sum(i.quantity * i.unit_price)       as revenue
from raw.order_items i
join raw.products p using (product_id)
group by p.category
having sum(i.quantity * i.unit_price) > 10000
order by revenue desc;

-- ---- Conditional aggregation: pivot in one pass
select date_trunc('week', order_ts)::date               as week,
       count(*)                                          as orders,
       count(*) filter (where status = 'cancelled')      as cancelled,
       round(100.0 * count(*) filter (where status = 'cancelled') / count(*), 1) as cancel_pct
from raw.orders
group by all
order by week;

