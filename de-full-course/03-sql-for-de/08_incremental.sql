-- SQL for Data Engineering · Module 7: incremental loads, watermarks, idempotent re-runs and MERGE
-- The code from the video, in the order it is shown.

-- ---- Day 1: first load up to 20 Nov
create table fct_orders as
select order_id, customer_id, order_ts, status, loaded_at
from raw.orders where loaded_at < '2026-11-21';
select count(*) as rows, max(loaded_at) as watermark from fct_orders;

-- ---- The wrong incremental: filter on order time
select count(*) as would_be_missed
from raw.orders
where order_ts < '2026-11-21'                       -- order time says: already loaded
  and loaded_at >= '2026-11-21'                     -- but the row arrived later;

-- ---- The right incremental: MERGE on loaded_at
merge into fct_orders t
using (select * from raw.orders
       where loaded_at > (select max(loaded_at) from fct_orders)) s
on t.order_id = s.order_id
when matched then update set status = s.status, loaded_at = s.loaded_at
when not matched then insert values (s.order_id, s.customer_id, s.order_ts, s.status, s.loaded_at);
select count(*) as rows, count(distinct order_id) as orders,
       (select count(*) from raw.orders) as source_rows
from fct_orders;

-- ---- Run it again: idempotent
merge into fct_orders t
using (select * from raw.orders where loaded_at >= '2026-11-25') s   -- overlap on purpose
on t.order_id = s.order_id
when matched then update set status = s.status, loaded_at = s.loaded_at
when not matched then insert values (s.order_id, s.customer_id, s.order_ts, s.status, s.loaded_at);
select count(*) as rows, count(distinct order_id) as orders from fct_orders;

