-- Each query must return ZERO rows.
-- 1. One row per event
SELECT event_id FROM workspace.shop.silver_events GROUP BY event_id HAVING count(*) > 1;
-- 2. Every order's status is the status of its newest event
WITH latest AS (
  SELECT order_id, max_by(event_type, struct(event_ts, status_rank)) AS status FROM workspace.shop.silver_events GROUP BY order_id)
SELECT o.order_id FROM workspace.shop.silver_orders o JOIN latest l USING (order_id) WHERE o.status <> l.status;
-- 3. Exact gold equals a full recompute from silver
WITH r AS (
  SELECT window(event_ts, '10 minutes').start AS window_start, count(*) AS n, sum(amount) AS amt
  FROM workspace.shop.silver_events WHERE event_type = 'paid' GROUP BY 1)
SELECT * FROM r FULL JOIN workspace.shop.gold_sales_10min g USING (window_start)
WHERE r.n IS DISTINCT FROM g.paid_orders OR r.amt IS DISTINCT FROM g.paid_amount;
