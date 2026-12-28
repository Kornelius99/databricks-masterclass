-- SQL for Data Engineering · Module 3: inner, left, anti and full outer joins, and the fan-out trap
-- The code from the video, in the order it is shown.

-- ---- LEFT JOIN: customers and their order count
select c.customer_id, c.city, count(o.order_id) as orders
from raw.customers c
left join raw.orders o on o.customer_id = c.customer_id
group by all
order by orders, c.customer_id
limit 5;

-- ---- ANTI JOIN: who never ordered?
select count(*) as never_ordered
from raw.customers c
where not exists (select 1 from raw.orders o where o.customer_id = c.customer_id);

-- ---- The fan-out trap
select count(*)                 as joined_rows,
       count(distinct o.order_id) as orders,
       sum(case when o.status = 'cancelled' then 1 else 0 end) as cancelled_counted
from raw.orders o
join raw.order_items i using (order_id);

-- ---- FULL OUTER JOIN: reconcile two systems
with a as (select distinct order_id from raw.orders),
     b as (select distinct order_id from raw.order_events)
select count(*) filter (where a.order_id is not null and b.order_id is not null) as in_both,
       count(*) filter (where b.order_id is null)  as only_in_orders,
       count(*) filter (where a.order_id is null)  as only_in_events
from a full outer join b on a.order_id = b.order_id;

