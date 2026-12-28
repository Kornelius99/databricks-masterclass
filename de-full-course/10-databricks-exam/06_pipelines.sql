-- Databricks Data Engineer Associate Exam Prep · Section 3 (cont.): Lakeflow Declarative Pipelines: streaming tables, materialized views, expectations
-- The code from the video, in the order it is shown.

-- ---- A pipeline in SQL
-- (shown, not run) Shown, not run: declarative pipelines run on Databricks.
-- CREATE OR REFRESH STREAMING TABLE bronze_orders
-- AS SELECT * FROM STREAM read_files('/Volumes/dev/sales/landing/orders/', format => 'json');
-- 
-- CREATE OR REFRESH STREAMING TABLE silver_orders (
--   CONSTRAINT valid_id     EXPECT (order_id IS NOT NULL) ON VIOLATION DROP ROW,
--   CONSTRAINT valid_amount EXPECT (amount >= 0)          ON VIOLATION FAIL UPDATE,
--   CONSTRAINT has_customer EXPECT (customer_id IS NOT NULL)
-- ) AS SELECT order_id, customer_id, amount, CAST(ts AS DATE) AS order_date
--      FROM STREAM(bronze_orders);
-- 
-- CREATE OR REFRESH MATERIALIZED VIEW gold_daily_sales
-- AS SELECT order_date, sum(amount) AS revenue FROM silver_orders GROUP BY order_date;

