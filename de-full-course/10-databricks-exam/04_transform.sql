-- Databricks Data Engineer Associate Exam Prep · Section 3: transformation and modelling: arrays, higher-order functions, CTAS, views, MERGE (live)
-- The code from the video, in the order it is shown.

-- ---- Nested data: explode and higher-order functions
SELECT order_id, items,
       transform(items, i -> i.qty)          AS qtys,
       filter(items, i -> i.qty > 1)         AS multi,
       aggregate(items, 0, (acc, i) -> acc + i.qty) AS total_qty
FROM bronze_orders ORDER BY order_id LIMIT 4;

-- ---- explode: one row per element
CREATE OR REPLACE TEMP VIEW order_lines AS
SELECT order_id, customer_id, line.sku, line.qty
FROM bronze_orders LATERAL VIEW explode(items) AS line;
SELECT count(*) AS lines, count(DISTINCT order_id) AS orders FROM order_lines;

-- ---- CTAS: silver table with dedupe
INSERT INTO bronze_orders SELECT * FROM bronze_orders WHERE order_id <= 10;
CREATE OR REPLACE TABLE silver_orders USING DELTA AS
SELECT order_id, customer_id, amount, CAST(ts AS DATE) AS order_date
FROM (SELECT *, row_number() OVER (PARTITION BY order_id ORDER BY ts DESC) AS rn
      FROM bronze_orders)
WHERE rn = 1;
SELECT (SELECT count(*) FROM bronze_orders) AS bronze_rows, count(*) AS silver_rows FROM silver_orders;

-- ---- MERGE: upsert changes
CREATE OR REPLACE TEMP VIEW updates AS
SELECT * FROM VALUES (1, 'C001', 999.0, DATE'2026-12-04'), (500, 'C010', 42.0, DATE'2026-12-04')
  AS t(order_id, customer_id, amount, order_date);
MERGE INTO silver_orders t USING updates s ON t.order_id = s.order_id
WHEN MATCHED THEN UPDATE SET *
WHEN NOT MATCHED THEN INSERT *;
SELECT * FROM silver_orders WHERE order_id IN (1, 500) ORDER BY order_id;

