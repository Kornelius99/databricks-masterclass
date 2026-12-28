# dbt for Data Engineers · Module 6: Incremental models: is_incremental(), late data, duplicates, unique_key, full refresh
# The code from the video, in the order it is shown.

# ---- First run: builds everything
dbt run --select fct_web_events

# ---- Load it
python load_new_events.py

# ---- Incremental run
dbt run --select fct_web_events

# ---- Run version 2
dbt run --select fct_web_events

# ---- What dbt ran
cat target/run/shopflow/models/marts/fct_web_events.sql

# ---- Run it again: idempotent
dbt run --select fct_web_events
(count rows again)

