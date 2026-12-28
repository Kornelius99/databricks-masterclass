-- Databricks Data Engineer Associate Exam Prep · Section 2: ingestion: Auto Loader, COPY INTO, and incremental streaming with checkpoints (live)
-- The code from the video, in the order it is shown.

-- ---- COPY INTO
-- (shown, not run) Shown, not run: COPY INTO is a Databricks SQL command.
-- CREATE TABLE IF NOT EXISTS dev.sales.bronze_orders_copy;
-- COPY INTO dev.sales.bronze_orders_copy
-- FROM '/Volumes/dev/sales/landing/orders/'
-- FILEFORMAT = JSON
-- FORMAT_OPTIONS ('inferSchema' = 'true')
-- COPY_OPTIONS ('mergeSchema' = 'true');

