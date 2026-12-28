-- SQL for Data Engineering · Module 1: SELECT, WHERE, ORDER BY, CASE and handling NULL
-- The code from the video, in the order it is shown.

-- ---- Filter and sort
select order_id, customer_id, order_ts, status
from raw.orders
where status = 'cancelled'
  and order_ts >= '2026-11-20'
order by order_ts
limit 5;

-- ---- NULL is not a value
select count(*)                                as customers,
       count(email)                            as with_email,
       count(*) filter (where email is null)   as email_is_null,
       count(*) filter (where email = null)    as email_equals_null   -- always 0!
from raw.customers;

-- ---- COALESCE and CASE
select customer_id,
       coalesce(email, 'missing@unknown') as email_clean,
       case when country in ('UK', 'DE') then 'Europe'
            when country = 'IN'          then 'Asia'
            else 'Americas' end           as region
from raw.customers
where email is null
limit 5;

-- ---- Distinct values: profile before you build
select status, count(*) as orders,
       round(100.0 * count(*) / sum(count(*)) over (), 1) as pct
from raw.orders
group by status
order by orders desc;

