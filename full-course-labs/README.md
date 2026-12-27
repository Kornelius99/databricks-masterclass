# Data Engineering Full Course: hands-on labs

Code for the 18 hands-on labs that go with the Lakehouse Lab **Data Engineering Full Course** on YouTube.
Every lab runs on the ShopFlow practice data in [`../datasets/shopflow/csv`](../datasets/shopflow/csv).

## Run a lab

```bash
pip install pyspark delta-spark
cd full-course-labs
python fl01_sql.py
```

Each `# %%` block is one slide of the video, so you can also open the files in VS Code or Jupyter and run them block by block.
Some labs plant bad data on purpose (duplicates, corrupt JSON lines, a bad release) to show how to catch it. The API in lab 4 is a local mock, a simulation.

| Lab | Topic |
|---|---|
| `fl01_sql.py` | SQL on ShopFlow: revenue, top customers, the order funnel |
| `fl02_sql_patterns.py` | SQL interview patterns on ShopFlow: dedupe, running totals, gaps, top-N |
| `fl03_python_clean.py` | Python ETL: clean a messy customer import, validate, quarantine |
| `fl04_api_ingest.py` | Ingest a paginated orders API: pages, retries, bronze files, a watermark |
| `fl05_pyspark_df.py` | PySpark DataFrames on ShopFlow: read, schema, clean, aggregate |
| `fl06_clv_rfm.py` | Joins + windows: customer lifetime value and RFM segments |
| `fl07_json_events.py` | Nested JSON web events: corrupt records, structs, arrays, a funnel |
| `fl08_perf.py` | Make a slow ShopFlow report fast: read the plan, prune, broadcast, cache |
| `fl09_delta_merge.py` | Delta Lake on ShopFlow: daily MERGE, history, time travel, restore |
| `fl10_streaming.py` | Streaming ShopFlow orders: micro-batches, checkpoints, watermark, windowed revenue |
| `fl11_pii.py` | Protect ShopFlow customer data: hashing, salting, masking, tokenisation, a secure view |
| `fl12_medallion.py` | Final project: the ShopFlow medallion pipeline, end to end, with quality gates |
| `fl13_scd2.py` | SCD Type 2 on ShopFlow customers with Delta MERGE, and an as-of join |
| `fl14_incremental.py` | Incremental loads: a watermark column vs Delta Change Data Feed |
| `fl15_star.py` | Build the ShopFlow star schema: dim_date, dim_customer, dim_product, dim_channel, fct_sales |
| `fl16_tests.py` | Unit tests for ShopFlow transforms: tiny inputs, exact expectations, a bug caught |
| `fl17_incident.py` | Bad data after a release: detect, triage, trace, fix forward, prevent |
| `fl18_drill.py` | Interview drill: 10 live coding questions on ShopFlow |
