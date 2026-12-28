-- SQL for Data Engineering · Module 6: deduplication, latest record per key with QUALIFY, and tie-breakers
-- The code from the video, in the order it is shown.

-- ---- Find the duplicates
select count(*)                                                     as events,
       count(*) - (select count(*) from (select distinct * from raw.order_events)) as exact_duplicates
from raw.order_events;

-- ---- Show a few duplicated keys
select order_id, status, event_ts, count(*) as copies
from raw.order_events
group by all
having count(*) > 1
order by order_id
limit 5;

-- ---- Latest status per order with QUALIFY
create table current_status as
select order_id, status, event_ts
from raw.order_events
qualify row_number() over (partition by order_id order by event_ts desc) = 1;
select (select count(*) from current_status)               as rows,
       (select count(distinct order_id) from raw.orders)   as orders,
       (select count(*) from current_status c join raw.orders o using (order_id) where c.status <> o.status) as mismatches;

-- ---- Deterministic tie-breakers
-- (shown, not run) Shown, not run: our events table has no ingestion_id column.
-- -- two events with the same timestamp? row_number picks one at random.
-- qualify row_number() over (
--     partition by order_id
--     order by event_ts desc, ingestion_id desc   -- always add a unique tie-breaker
-- ) = 1;

