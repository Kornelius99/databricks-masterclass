# Free demo class: CSV → Delta table on Databricks

A messy ShopFlow orders file becomes a clean, trusted Delta table:
bronze → silver (with quarantine) → daily MERGE → time travel.

| File | What it is |
|---|---|
| `demo_csv_to_delta.py` | The Databricks notebook. Import it: Workspace → Import → File |
| `data/orders_raw.csv` | Day 1: 1,020 rows with duplicates, missing customers, bad amounts and dates, messy status text |
| `data/orders_day2.csv` | Day 2: 39 status updates + 60 new orders |
| `make_demo_data.py` | Rebuilds the two files from the ShopFlow dataset |
| `run_locally.py` | Runs the notebook outside Databricks (PySpark 4 + delta-spark) to check every cell |
| `RECORDING_SCRIPT.md` | What to say and what you'll see in each part |

## Run it on Databricks Free Edition
1. Sign up free: https://www.databricks.com/learn/free-edition
2. Import `demo_csv_to_delta.py` and run the first cell (it creates the schema and the volume).
3. Upload `data/orders_raw.csv` to the volume `workspace.shopflow_demo.raw` and run the cells in order.
4. Before part 6, upload `data/orders_day2.csv` to the same volume.

To start again from scratch: `DROP SCHEMA IF EXISTS workspace.shopflow_demo CASCADE`
