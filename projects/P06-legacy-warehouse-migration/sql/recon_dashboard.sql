-- 1. Cutover readiness: the last recon run, every check
SELECT object, check, source_value, target_value, status
FROM workspace.sales_dw.ops_recon_results
WHERE run_id = (SELECT max(run_id) FROM workspace.sales_dw.ops_recon_results)
ORDER BY status, object, check;

-- 2. Trend: failed checks per night of the parallel run (sign-off needs N clean nights in a row)
SELECT run_id, count_if(status = 'fail') AS failed, count(*) AS checks
FROM workspace.sales_dw.ops_recon_results GROUP BY run_id ORDER BY run_id DESC;

-- 3. Which rows and columns differ (sample)
SELECT run_id, object, kind, columns, key FROM workspace.sales_dw.ops_recon_row_diffs ORDER BY run_id DESC, object LIMIT 100;

-- 4. Watermarks: how far each incremental table has read
SELECT table_name, max(high_water_mark) AS high_water_mark, max(updated_at) AS updated_at
FROM workspace.sales_dw.ops_watermarks GROUP BY table_name;

-- 5. What the legacy purge jobs deleted (kept here as soft deletes)
SELECT order_id, deleted_at FROM workspace.sales_dw.silver_orders WHERE is_deleted ORDER BY deleted_at DESC;

-- 6. The migrated report
SELECT * FROM workspace.sales_dw.gold_monthly_revenue ORDER BY month, country;
