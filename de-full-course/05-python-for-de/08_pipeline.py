# Python for Data Engineering · Module 7: one pipeline: extract, validate, load, logging, config, run by date
# The code from the video, in the order it is shown.

# ---- Backfill all days, twice
import importlib, pipeline; importlib.reload(pipeline)
for attempt in (1, 2):
    for day in ["2026-12-01", "2026-12-02", "2026-12-03"]:
        print(attempt, pipeline.run(day))
import duckdb
duckdb.connect("warehouse.duckdb").execute("select count(*), count(distinct order_id) from orders").fetchone()

