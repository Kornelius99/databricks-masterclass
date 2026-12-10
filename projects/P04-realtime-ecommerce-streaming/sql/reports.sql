-- 1. Live dashboard tile: sales per 10 minutes (fast; can miss events later than 20 minutes)
SELECT window_start, paid_orders, paid_amount FROM workspace.shop.gold_live_sales_10min ORDER BY window_start DESC;

-- 2. Finance number: exact sales per 10 minutes (includes late events)
SELECT window_start, paid_orders, paid_amount, updated_at FROM workspace.shop.gold_sales_10min ORDER BY window_start DESC;

-- 3. How far is live from exact? (only for windows the live stream has closed)
SELECT e.window_start, e.paid_amount AS exact, l.paid_amount AS live, e.paid_amount - l.paid_amount AS missed_by_live
FROM workspace.shop.gold_sales_10min e JOIN workspace.shop.gold_live_sales_10min l USING (window_start)
WHERE e.paid_amount <> l.paid_amount;

-- 4. Order funnel right now
SELECT status, count(*) AS orders, sum(amount) AS value FROM workspace.shop.silver_orders GROUP BY status;

-- 5. Feed health: how late do events arrive? (p50 / p95 / max minutes)
SELECT percentile(arrival_delay_min, 0.5) AS p50, percentile(arrival_delay_min, 0.95) AS p95, max(arrival_delay_min) AS max
FROM workspace.shop.silver_events;

-- 6. Stream health: rows and duration per micro-batch, and where the watermark is
SELECT query, batch_id, input_rows, duration_ms, watermark, progress_ts
FROM workspace.shop.ops_stream_progress ORDER BY progress_ts DESC LIMIT 50;
