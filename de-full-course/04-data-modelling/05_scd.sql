-- Data Modelling for Data Engineers · Module 4: slowly changing dimensions: Type 1 vs Type 2, and what each does to your reports
-- The code from the video, in the order it is shown.

-- ---- Type 1: overwrite
create table dim_customer_t1 as select * from dim_customer;
update dim_customer_t1 set city = 'London' where customer_id = 'C0001';
select c.city, count(distinct f.order_id) as orders, sum(f.amount) as revenue
from fct_order_line f join dim_customer_t1 c using (customer_key)
where c.customer_id = 'C0001' group by 1;

-- ---- Type 2: close the old row, insert a new one
create table dim_customer_t2 as
select *, date '2000-01-01' as valid_from,
       date '9999-12-31' as valid_to, true as is_current
from dim_customer;
update dim_customer_t2 set valid_to = date '2026-11-15', is_current = false
where customer_id = 'C0001';
insert into dim_customer_t2
select (select max(customer_key) + 1 from dim_customer_t2), 'C0001', 'London',
       country, date '2026-11-15', date '9999-12-31', true
from dim_customer where customer_id = 'C0001';
select customer_key, customer_id, city, valid_from, valid_to, is_current
from dim_customer_t2 where customer_id = 'C0001';

-- ---- Facts point to the version that was true
select c.city, count(distinct f.order_id) as orders, sum(f.amount) as revenue
from fct_order_line f
join dim_date d using (date_key)
join dim_customer_t2 c
  on c.customer_id = (select customer_id from dim_customer where customer_key = f.customer_key)
 and d.date >= c.valid_from and d.date < c.valid_to
where c.customer_id = 'C0001' group by 1 order by 1;

