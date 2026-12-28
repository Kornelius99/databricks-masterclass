-- Data Engineering System Design · Module 6: Design round 2: CDC from an e-commerce database into the lakehouse
-- The code from the video, in the order it is shown.

-- ---- MERGE the latest change per key
-- (shown, not run) Shown in the video, not run.
-- MERGE INTO silver_orders t
-- USING (
--   SELECT * FROM cdc
--   QUALIFY row_number() OVER (PARTITION BY order_id ORDER BY lsn DESC) = 1
-- ) s
-- ON t.order_id = s.order_id
-- WHEN MATCHED AND s.op = 'd' THEN DELETE
-- WHEN MATCHED AND s.lsn > t.lsn THEN
--   UPDATE SET status = s.status, amount = s.amount, lsn = s.lsn
-- WHEN NOT MATCHED AND s.op <> 'd' THEN
--   INSERT VALUES (s.order_id, s.status, s.amount, s.lsn);

