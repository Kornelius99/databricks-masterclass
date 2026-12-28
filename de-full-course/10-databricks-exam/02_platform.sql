-- Databricks Data Engineer Associate Exam Prep · Section 1: the Databricks Intelligence Platform: compute, catalogs, managed vs external tables
-- The code from the video, in the order it is shown.

-- ---- Unity Catalog names: catalog.schema.table
-- (shown, not run) Shown, not run: this needs a Databricks workspace with Unity Catalog.
-- CREATE CATALOG IF NOT EXISTS dev;
-- CREATE SCHEMA IF NOT EXISTS dev.sales;
-- CREATE TABLE dev.sales.orders (order_id BIGINT, amount DECIMAL(10,2));
-- CREATE VOLUME dev.sales.landing;          -- governed files: /Volumes/dev/sales/landing/
-- USE CATALOG dev; USE SCHEMA sales;
-- SELECT * FROM orders;                     -- resolves to dev.sales.orders;

