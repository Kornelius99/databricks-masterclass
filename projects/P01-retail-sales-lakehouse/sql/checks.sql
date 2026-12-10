-- Data quality checks an analyst or on-call engineer can run at any time.

-- Every day reconciles: bronze = duplicates + quarantine + silver, and gold = silver revenue
SELECT sale_date, bronze_rows, duplicates_removed, quarantined, silver_rows,
       bronze_rows = duplicates_removed + quarantined + silver_rows AS rows_ok,
       silver_revenue = gold_revenue AS revenue_ok
FROM retail.ops_run_log
ORDER BY sale_date;

-- Why rows were rejected, per day
SELECT _file_date, reject_reason, COUNT(*) AS rows
FROM retail.quarantine_sales
GROUP BY _file_date, reject_reason
ORDER BY _file_date, rows DESC;

-- Primary key check: must return 0 rows
SELECT order_id, COUNT(*) FROM retail.silver_sales GROUP BY order_id HAVING COUNT(*) > 1;
