# dbt for Data Engineers · Module 1: Setup, project anatomy, profiles, loading raw data, and your first model
# The code from the video, in the order it is shown.

# ---- Install dbt Core + the DuckDB adapter
pip install dbt-duckdb
dbt --version

# ---- Load the raw data
python load_raw.py

# ---- dbt debug: check the setup
dbt debug

# ---- dbt run
dbt run

# ---- What dbt actually ran
cat target/run/shopflow/models/staging/stg_orders.sql

