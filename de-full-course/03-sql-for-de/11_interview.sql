-- SQL for Data Engineering · Module 10: 5 classic SQL interview problems, solved live
-- The code from the video, in the order it is shown.

-- ---- Q1: top 2 products by revenue in each category
select category, product_name, revenue
from (select p.category, p.product_name, sum(i.quantity * i.unit_price) as revenue
      from raw.order_items i join raw.products p using (product_id) group by all)
qualify dense_rank() over (partition by category order by revenue desc) <= 2
order by category, revenue desc;

-- ---- Q2: second highest order value
with t as (select order_id, sum(quantity * unit_price) as amount from raw.order_items group by 1)
select distinct amount as second_highest
from t
qualify dense_rank() over (order by amount desc) = 2;

-- ---- Q3: customers who ordered on 3+ consecutive days
with d as (select distinct customer_id, order_ts::date as day from raw.orders),
g as (select customer_id, day,
             day - (row_number() over (partition by customer_id order by day))::int as grp
      from d)
select customer_id, min(day) as streak_start, count(*) as days
from g group by customer_id, grp
having count(*) >= 3
order by days desc, customer_id;

-- ---- Q4: month-over-month style growth, week over week
with w as (select date_trunc('week', order_ts)::date as week, count(*) as orders
           from raw.orders group by 1)
select week, orders,
       lag(orders) over (order by week) as prev_week,
       round(100.0 * (orders - lag(orders) over (order by week)) / lag(orders) over (order by week), 1) as growth_pct
from w order by week;

-- ---- Q5: percentage of customers who ordered again within 7 days
with o as (select customer_id, order_ts,
                  lead(order_ts) over (partition by customer_id order by order_ts) as next_ts
           from raw.orders),
firsts as (select * from o qualify row_number() over (partition by customer_id order by order_ts) = 1)
select count(*) as customers,
       count(*) filter (where next_ts <= order_ts + interval 7 day) as repeat_7d,
       round(100.0 * count(*) filter (where next_ts <= order_ts + interval 7 day) / count(*), 1) as pct
from firsts;

