-- Microsoft Fabric · Module 2: The Fabric lakehouse, Files vs Tables, Delta, shortcuts and the SQL endpoint
-- The code from the video, in the order it is shown.

-- ---- Query it with Spark SQL
SELECT _source_file, count(*) AS rows, count(DISTINCT order_id) AS orders
FROM orders_raw
GROUP BY _source_file
ORDER BY _source_file;

-- ---- The SQL analytics endpoint
-- (shown, not run) Shown in the video, not run.
-- -- Connect any T-SQL tool (SSMS, VS Code) to the lakehouse's SQL endpoint
-- SELECT TOP 10 order_id, customer_id, quantity, _source_file
-- FROM   LH_Bronze.dbo.orders_raw
-- ORDER  BY order_id;
-- 
-- -- Cross-database query: lakehouse table joined to a warehouse table
-- SELECT o.order_id, c.city
-- FROM   LH_Silver.dbo.orders AS o
-- JOIN   WH_Gold.dbo.dim_customer AS c ON c.customer_id = o.customer_id;
-- 
-- -- Read-only: CREATE VIEW, CREATE FUNCTION and GRANT work; INSERT/UPDATE do not;

