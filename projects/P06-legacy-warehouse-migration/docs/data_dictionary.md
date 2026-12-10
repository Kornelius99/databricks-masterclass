# Data dictionary: P06 migration

All silver tables carry `is_deleted`, `deleted_at`, `_run_id` and `_loaded_at`.

| Table | Key | Columns (translated from legacy) |
|---|---|---|
| silver_customers | customer_id | full_name, email (lower, '' → NULL), country, created_at (timestamp), source_modified_at |
| silver_products | product_id | product_name, category, list_price (decimal(10,2), from REAL) |
| silver_orders | order_id | customer_id (trimmed), order_date (from dd/MM/yyyy), status (C/X/P → names), channel, source_modified_at |
| silver_order_lines | order_id, line_no | product_id, qty, unit_price (cents / 100), discount_pct (NULL → 0), net_amount = round(qty × price × (1 − disc/100), 2) |
| gold_monthly_revenue | month, country | orders, revenue = round(sum of unrounded line amounts, 2), completed orders only, customer's current country |
| ops_watermarks | table_name (append) | high_water_mark (max source `last_modified` read), run_id, updated_at |
| ops_recon_results | run_id, object, check | source_value, target_value, status (pass/fail), checked_at |
| ops_recon_row_diffs | run_id, object, key | kind (missing_in_target / missing_in_source / mismatch), columns that differ |

## Known differences
| Id | Object | Difference | Tolerance | Reason |
|---|---|---|---|---|
| KD-01 | order_lines.net_amount | up to 0.01 per line | 0.01 per row; sum ≤ 0.01 × rows | legacy rounds in floating point; lakehouse uses decimal HALF_UP |
| KD-02 | monthly_revenue.revenue | up to 0.01 per row | 0.01 | legacy sums floats |
