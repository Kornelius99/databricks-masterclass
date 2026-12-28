-- Microsoft Fabric · Module 6: The Fabric Warehouse and T-SQL, and the gold star schema
-- The code from the video, in the order it is shown.

-- ---- Creating gold tables in the warehouse
-- (shown, not run) Shown in the video, not run.
-- CREATE TABLE dbo.dim_customer (
--     customer_key  INT          NOT NULL,
--     customer_id   VARCHAR(10)  NOT NULL,
--     name          VARCHAR(100),
--     city          VARCHAR(50),
--     valid_from    DATE         NOT NULL,
--     valid_to      DATE,
--     is_current    BIT          NOT NULL,
--     loaded_at     DATETIME2(6) NOT NULL);
-- 
-- ALTER TABLE dbo.dim_customer
--     ADD CONSTRAINT pk_dim_customer PRIMARY KEY NONCLUSTERED (customer_key) NOT ENFORCED;

-- ---- Loading the warehouse: three patterns
-- (shown, not run) Shown in the video, not run.
-- -- 1. From files in Azure storage or OneLake: the fastest bulk load
-- COPY INTO dbo.stg_orders
-- FROM 'https://shopflowlake.dfs.core.windows.net/exports/orders/*.parquet'
-- WITH (FILE_TYPE = 'PARQUET');
-- 
-- -- 2. Straight from a lakehouse table: cross-database, no copy step
-- INSERT INTO dbo.stg_orders
-- SELECT order_id, customer_id, product_id, quantity, order_ts
-- FROM   LH_Silver.dbo.orders;
-- 
-- -- 3. Create and fill in one statement
-- CREATE TABLE dbo.dim_product AS
-- SELECT product_id, product_name, category, price FROM LH_Silver.dbo.products;

-- ---- A transactional load procedure
-- (shown, not run) Shown in the video, not run.
-- CREATE PROCEDURE dbo.load_fact_sales @run_date DATE AS
-- BEGIN
--     BEGIN TRANSACTION;
--         DELETE FROM dbo.fact_sales WHERE order_date = @run_date;     -- re-runnable
-- 
--         INSERT INTO dbo.fact_sales (order_id, order_date, customer_key, product_id, quantity, amount)
--         SELECT o.order_id, CAST(o.order_ts AS DATE), c.customer_key, o.product_id,
--                o.quantity, o.quantity * p.price
--         FROM   LH_Silver.dbo.orders o
--         JOIN   dbo.dim_product  p ON p.product_id = o.product_id
--         JOIN   dbo.dim_customer c ON c.customer_id = o.customer_id
--                                  AND CAST(o.order_ts AS DATE) >= c.valid_from
--                                  AND (c.valid_to IS NULL OR CAST(o.order_ts AS DATE) < c.valid_to)
--         WHERE  CAST(o.order_ts AS DATE) = @run_date;
--     COMMIT;
-- END;

-- ---- Clone, time travel and snapshots
-- (shown, not run) Shown in the video, not run.
-- -- Zero-copy clone: a new table pointing at the same files (instant)
-- CREATE TABLE dbo.fact_sales_before_fix AS CLONE OF dbo.fact_sales;
-- 
-- -- Query the table as it was (within the retention period)
-- SELECT SUM(amount) FROM dbo.fact_sales
-- OPTION (FOR TIMESTAMP AS OF '2026-12-05T06:00:00');
-- 
-- -- Warehouse snapshot: a read-only, point-in-time view of the whole warehouse
-- -- Reports read the snapshot while the nightly load runs;

-- ---- Gold dimensions
CREATE OR REPLACE TABLE lh_gold.dim_customer USING DELTA AS
SELECT dense_rank() OVER (ORDER BY customer_id, valid_from) AS customer_key, *
FROM lh_silver.dim_customer;

CREATE OR REPLACE TABLE lh_gold.dim_product USING DELTA AS SELECT * FROM lh_silver.products;

SELECT customer_key, customer_id, city, valid_from, valid_to, is_current
FROM lh_gold.dim_customer ORDER BY customer_key;

-- ---- The fact table: the as-of join
CREATE OR REPLACE TABLE lh_gold.fact_sales USING DELTA AS
SELECT o.order_id, CAST(o.order_ts AS DATE) AS order_date, c.customer_key,
       o.product_id, o.quantity, o.quantity * p.price AS amount
FROM lh_silver.orders o
JOIN lh_gold.dim_product  p ON p.product_id = o.product_id
JOIN lh_gold.dim_customer c ON c.customer_id = o.customer_id
 AND CAST(o.order_ts AS DATE) >= c.valid_from
 AND (c.valid_to IS NULL OR CAST(o.order_ts AS DATE) < c.valid_to);

SELECT * FROM lh_gold.fact_sales WHERE order_id IN ('O1002', 'O1006', 'O1011') ORDER BY order_id;

-- ---- The business question
SELECT c.city, count(*) AS orders, sum(f.amount) AS revenue
FROM lh_gold.fact_sales f
JOIN lh_gold.dim_customer c USING (customer_key)
GROUP BY c.city
ORDER BY revenue DESC;

