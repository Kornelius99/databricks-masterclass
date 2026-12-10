# Data dictionary · P01 Retail sales lakehouse

## Landing files
| File | Columns | Notes |
|---|---|---|
| `sales/sales_YYYYMMDD.csv` | order_id, store_id, product_id, qty, price, sold_at | One file per trading day. May contain re-sent rows and bad values |
| `products.json` | product_id, name, category, list_price | JSON lines, full catalogue every day |
| `stores.csv` | store_id, store_name, country | Full store list |

## silver_sales (grain: one row per order)
| Column | Type | Meaning |
|---|---|---|
| order_id | string | Till order id. Primary key |
| store_id | string | Store that made the sale (exists in stores) |
| product_id | string | Product sold (exists in products) |
| category | string | Product category at load time |
| qty | int | Units, always > 0 |
| price | decimal(10,2) | Unit price actually charged |
| revenue | decimal(12,2) | qty × price |
| sold_at | timestamp (UTC) | When the sale happened |
| sale_date | date | Trading day; partition column. Always equals the file's date |
| _source_file | string | Landing file the row came from |

## quarantine_sales
All raw columns as strings, plus:

| Column | Meaning |
|---|---|
| reject_reason | `qty_not_positive`, `price_not_numeric`, `price_negative`, `unknown_product`, `unknown_store`, `bad_timestamp`, `sale_date_mismatch`, `conflicting_order_id` |
| _file_date | Day of the file it came from |
| _quarantined_at | When it was rejected |

## gold_daily_sales (grain: day × store × category)
| Column | Type | Meaning |
|---|---|---|
| sale_date | date | Trading day |
| store_id, store_name, country | string | Store |
| category | string | Product category |
| orders | bigint | Distinct orders |
| units | bigint | Units sold |
| revenue | decimal(14,2) | Revenue |

## ops_run_log (grain: one row per day, latest run)
bronze_rows, duplicates_removed, quarantined, silver_rows, silver_revenue, gold_revenue, run_at.
A run only writes here after both reconciliation checks pass.
