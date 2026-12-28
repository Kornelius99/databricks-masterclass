# dbt for Data Engineers · Module 2: Sources, freshness, staging models, ref() and the DAG
# The code from the video, in the order it is shown.

# ---- Build the staging layer
dbt run

# ---- Is the raw data fresh?
dbt source freshness

# ---- Select part of the DAG
dbt run --select +int_order_lines

# ---- ref() compiled
sed -n '2,9p' target/compiled/shopflow/models/intermediate/int_order_lines.sql

# ---- Explore the DAG from the command line
dbt ls --select source:shop.order_items+ source:shop.products+

