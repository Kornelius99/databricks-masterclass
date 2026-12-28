# dbt for Data Engineers · Module 7: Snapshots: tracking history with SCD Type 2, and point-in-time joins
# The code from the video, in the order it is shown.

# ---- Take the first snapshot
dbt snapshot

# ---- Apply the changes, snapshot again
python load_customer_changes.py
dbt snapshot

# ---- Build it
dbt run --select dim_customers_history

