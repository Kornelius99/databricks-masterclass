-- Data Modelling for Data Engineers · Module 2: dimensions, a date dimension, surrogate keys and the unknown member
-- The code from the video, in the order it is shown.

-- ---- A date dimension
create table dim_date as
select cast(strftime(d, '%Y%m%d') as int) as date_key, d::date as date, dayname(d) as weekday,
       date_trunc('week', d)::date as week_start, monthname(d) as month, year(d) as year,
       dayofweek(d) in (0, 6) as is_weekend
from range(date '2026-10-01', date '2027-01-01', interval 1 day) t(d);
select * from dim_date where date between '2026-11-27' and '2026-12-01';

-- ---- Surrogate keys + an Unknown member
create table dim_product as
select row_number() over (order by product_id) as product_key,
       product_id, product_name, category
from raw.products
union all select -1, null, 'Unknown', 'Unknown';
create table dim_customer as
select row_number() over (order by customer_id) as customer_key,
       customer_id, city, country
from raw.customers
union all select -1, null, 'Unknown', 'Unknown';
select * from dim_customer where customer_key in (1, 2, 500, -1) order by customer_key;

-- ---- Facts look up the keys
create table fct_order_line as
select cast(strftime(o.order_ts, '%Y%m%d') as int) as date_key,
       coalesce(c.customer_key, -1) as customer_key, coalesce(p.product_key, -1) as product_key,
       o.order_id, o.status, i.quantity, i.quantity * i.unit_price as amount
from raw.order_items i join raw.orders o using (order_id)
left join dim_customer c on c.customer_id = o.customer_id
left join dim_product p  on p.product_id  = i.product_id;
select count(*) as fact_rows, count(*) filter (where customer_key = -1) as unknown_customer,
       count(*) filter (where product_key = -1) as unknown_product from fct_order_line;

