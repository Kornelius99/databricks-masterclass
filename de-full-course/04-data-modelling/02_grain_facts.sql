-- Data Modelling for Data Engineers · Module 1: choose the grain, build the fact table, additive vs semi-additive measures
-- The code from the video, in the order it is shown.

-- ---- fct_order_line
create table fct_order_line as
select cast(strftime(o.order_ts, '%Y%m%d') as int) as date_key,
       o.customer_id, i.product_id, o.order_id, o.status,
       i.quantity, i.quantity * i.unit_price as amount
from raw.order_items i join raw.orders o using (order_id);
select * from fct_order_line order by order_id limit 5;

-- ---- Prove the grain
select (select count(*) from fct_order_line)                          as fact_rows,
       (select count(*) from raw.order_items)                         as source_lines,
       (select count(*) from (select distinct order_id, product_id from fct_order_line)) as distinct_grain,
       (select sum(amount) from fct_order_line)                       as fact_amount,
       (select sum(quantity * unit_price) from raw.order_items)       as source_amount;

-- ---- Semi-additive: the wrong sum
create table fct_stock_daily as
select d::date as day, product_id, 100 + (product_id * 7 + day(d) * 3) % 40 as units_on_hand
from raw.products, range(date '2026-11-01', date '2026-12-01', interval 1 day) t(d);
select (select sum(units_on_hand) from fct_stock_daily) as wrong_sum_over_month,
       round(avg(daily), 1)                             as avg_daily_stock,
       max(daily) filter (where day = date '2026-11-30') as stock_on_30_nov
from (select day, sum(units_on_hand) as daily from fct_stock_daily group by day);

