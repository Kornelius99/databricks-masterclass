-- SQL for Data Engineering · Module 8: SCD Type 2 in plain SQL, with a point-in-time join
-- The code from the video, in the order it is shown.

-- ---- Build dim_customer v1
create table dim_customer as
select row_number() over (order by customer_id) as customer_key,
       customer_id, city, country,
       signup_date::timestamp as valid_from,
       null::timestamp        as valid_to,
       true                   as is_current
from raw.customers;
select customer_key, customer_id, city, valid_from, valid_to, is_current
from dim_customer where customer_id in ('C0001', 'C0002');

-- ---- The source changes: 3 customers move
create table customers_new as select * from raw.customers;
update customers_new set city = 'London' where customer_id = 'C0001';
update customers_new set city = 'Pune', country = 'IN' where customer_id = 'C0002';
update customers_new set city = 'Boston', country = 'US' where customer_id = 'C0003';
select c.customer_id, d.city as old_city, c.city as new_city
from customers_new c join dim_customer d using (customer_id)
where d.is_current and (c.city <> d.city or c.country <> d.country);

-- ---- Step 1 + Step 2
create table changes as
select c.* from customers_new c join dim_customer d using (customer_id)
where d.is_current and (c.city <> d.city or c.country <> d.country);
update dim_customer set valid_to = timestamp '2026-11-15', is_current = false
where is_current and customer_id in (select customer_id from changes);
insert into dim_customer
select (select max(customer_key) from dim_customer) + row_number() over (order by customer_id),
       customer_id, city, country, timestamp '2026-11-15', null, true
from changes;
select customer_key, customer_id, city, valid_from::date as valid_from, valid_to::date as valid_to, is_current
from dim_customer where customer_id in ('C0001', 'C0002', 'C0003') order by customer_id, valid_from;

-- ---- Point-in-time join: the city at the time of the order
select o.order_id, o.order_ts::date as order_date, d.city as city_at_order_time
from raw.orders o
join dim_customer d
  on d.customer_id = o.customer_id
 and o.order_ts >= d.valid_from
 and o.order_ts <  coalesce(d.valid_to, timestamp '9999-12-31')
where o.customer_id = 'C0001'
order by o.order_ts;

