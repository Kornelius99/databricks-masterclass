-- Data Modelling for Data Engineers · Module 6: role-playing, degenerate, junk dimensions and bridge tables
-- The code from the video, in the order it is shown.

-- ---- Setup: a table this chapter needs (run first)
create table fct_order_lifecycle as select order_id,
    min(event_ts) filter (where status = 'placed') as placed_ts, min(event_ts) filter (where status = 'delivered') as delivered_ts
    from raw.order_events group by order_id;

-- ---- Role-playing: one dim_date, two roles
select od.weekday as ordered_on, dd.weekday as delivered_on, count(*) as orders
from fct_order_lifecycle l
join dim_date od on od.date = l.placed_ts::date
join dim_date dd on dd.date = l.delivered_ts::date
group by 1, 2 order by orders desc limit 5;

-- ---- Bridge table: many-to-many
create table dim_promo as select * from
  (values (1, 'BLACKFRIDAY'), (2, 'FREESHIP'), (3, 'NEWCUSTOMER')) t(promo_key, code);
create table bridge_order_promo as
select order_id, promo_key from raw.orders, dim_promo
where (promo_key = 1 and order_ts::date = '2026-11-27')
   or (promo_key = 2 and order_id % 5 = 0)
   or (promo_key = 3 and order_id % 11 = 0);
select p.code, count(distinct b.order_id) as orders, sum(f.amount) as revenue_touched
from bridge_order_promo b
join dim_promo p using (promo_key)
join fct_order_line f using (order_id)
group by 1 order by 1;

-- ---- Degenerate + junk dimensions
create table dim_order_flags as
select row_number() over (order by status) as flags_key, * from
  (select distinct status,
          status = 'cancelled' as is_cancelled,
          status in ('shipped', 'delivered') as has_shipped
   from raw.orders);
select * from dim_order_flags order by flags_key;

