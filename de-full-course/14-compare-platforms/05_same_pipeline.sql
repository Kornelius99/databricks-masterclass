-- Databricks vs Snowflake vs Fabric · The same pipeline in all three: PySpark run live, Snowflake and Fabric versions shown
-- The code from the video, in the order it is shown.

-- ---- Snowflake style: SQL (shown, not run)
-- (shown, not run) Shown, not run: this needs a Snowflake account.
-- COPY INTO raw.orders FROM @landing/orders/ FILE_FORMAT = (TYPE = CSV SKIP_HEADER = 1);
-- 
-- CREATE OR REPLACE DYNAMIC TABLE mart.daily_revenue
--   TARGET_LAG = '1 hour'  WAREHOUSE = transform_wh AS
-- SELECT order_date, COUNT(*) AS orders, ROUND(SUM(amount), 2) AS revenue
-- FROM (SELECT * FROM raw.orders
--       QUALIFY ROW_NUMBER() OVER (PARTITION BY order_id ORDER BY order_id) = 1)
-- WHERE amount > 0
-- GROUP BY order_date;

