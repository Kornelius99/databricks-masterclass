# P01 · Retail sales lakehouse

**Level:** beginner · **Stack:** PySpark, Delta Lake, Databricks SQL, Databricks Asset Bundles · **Runs on:** your laptop or Databricks Free Edition

A chain of six shops (UK, India, Canada, UAE) sends one sales file a day, plus a product catalogue and a store list.
Managers want **daily revenue by store and category**, and they want to trust it.

The files are messy, like real ones: the tills re-send batches, returns are keyed in as negative sales,
some products aren't in the catalogue, some prices are `N/A`, and one store id doesn't exist.
This project turns them into numbers you can defend, and **proves** it on every run.

## Architecture

```mermaid
flowchart LR
  A[landing/<br>sales_YYYYMMDD.csv<br>products.json<br>stores.csv] --> B[bronze_sales<br>raw strings + file name + load time]
  B --> C{validate}
  C -->|good| D[silver_sales<br>typed, deduplicated]
  C -->|bad + reason| Q[quarantine_sales]
  D --> G[gold_daily_sales<br>date x store x category]
  G --> R[ops_run_log<br>reconciliation per day]
  G --> S[Databricks SQL dashboard]
```

| Layer | Table | What it holds |
|---|---|---|
| Bronze | `bronze_sales`, `bronze_products`, `bronze_stores` | Exactly what arrived, all strings, plus `_source_file` and `_loaded_at` |
| Silver | `silver_sales` | Typed, exact duplicates removed, only valid rows. One row per `order_id` |
| Quarantine | `quarantine_sales` | Every rejected row, with `reject_reason`. Nothing is silently dropped |
| Gold | `gold_daily_sales` | Orders, units and revenue per day, store and category |
| Ops | `ops_run_log` | Row and revenue reconciliation for every run |

## The design decisions (and why)
- **Bronze keeps everything as strings.** A bad price can't break the load; it's caught in silver with a reason.
- **Quarantine, not delete.** The business can see and fix rejected rows. `reject_reason` says why.
- **Idempotent by day.** Each layer overwrites only that day's slice (`replaceWhere`), so a rerun or a corrected file never doubles revenue.
- **Reconciliation fails the run.** `bronze = duplicates + quarantine + silver` and `gold revenue = silver revenue`, or the job stops with an error.
- **Same code locally and on Databricks.** `Lake` switches between Delta folders and Unity Catalog tables; transformations don't change.

## Run it locally (about 2 minutes)
Needs Python 3.10+ and Java 17+.
```bash
pip install -r ../../requirements.txt
export PYTHONPATH=src
python -m retail.generate --landing landing --days 7
python -m retail.pipeline --landing landing --root lakehouse
pytest
```

## Results (7 days, seed 42)
```
2026-11-02  bronze  1515  dupes  15  quarantined  26  silver  1474  revenue 46600.73  OK
2026-11-03  bronze  1515  dupes  15  quarantined  19  silver  1481  revenue 44314.04  OK
...
2026-11-08  bronze  1515  dupes  15  quarantined  27  silver  1473  revenue 44568.23  OK
```
| Rejected because | Rows |
|---|---|
| qty_not_positive | 65 |
| unknown_product | 45 |
| price_not_numeric | 31 |
| unknown_store | 23 |

Every planted problem was caught: the counts match exactly what the generator planted. 105 re-sent rows were removed.
Silver and gold revenue both total **322,090.70**. Top category: Electronics (99,695.54). Top store: Dubai Mall (57,126.37).

## Acceptance checks (all enforced by `pytest`)
| Check | Test |
|---|---|
| Gold revenue = silver revenue | `test_gold_revenue_equals_silver_revenue` |
| No row lost: bronze = duplicates + quarantine + silver | `test_no_row_is_lost_between_bronze_and_silver` |
| Every planted problem is quarantined with the right reason | `test_every_planted_problem_is_quarantined_with_a_reason` |
| One row per order in silver | `test_order_id_is_unique_in_silver` |
| Re-running a day doesn't double the numbers | `test_rerunning_a_day_does_not_double_the_numbers` |
| Reconciliation fails loudly | `test_reconciliation_fails_loudly_when_rows_go_missing` |

## Run it on Databricks
1. Run [`sql/00_setup_databricks.sql`](sql/00_setup_databricks.sql), then upload the generated `landing/` folder to the volume.
2. Deploy the job with the [Asset Bundle](deploy/databricks.yml):
   ```bash
   cd deploy
   databricks bundle deploy -t dev
   databricks bundle run retail_daily -t dev
   ```
3. Build the dashboard from [`sql/dashboard.sql`](sql/dashboard.sql) (3 charts) and keep [`sql/checks.sql`](sql/checks.sql) as your on-call queries.

## Make it yours (do at least one before you put it on your CV)
- Add a **late file**: a day's file re-sent with corrections. Show the rerun fixes gold without doubling.
- Add a `gold_product_performance` table and a fourth chart.
- Turn quarantine into an **alert**: fail the run if more than 2% of a day's rows are rejected.

Files: [data dictionary](docs/data_dictionary.md) · [how to talk about it in an interview](INTERVIEW.md)
