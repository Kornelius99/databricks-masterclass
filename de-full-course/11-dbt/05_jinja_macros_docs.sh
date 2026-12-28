# dbt for Data Engineers · Module 5: Jinja, macros, run_query, packages, and documentation with lineage
# The code from the video, in the order it is shown.

# ---- See what Jinja produced
dbt compile --select monthly_channel_revenue

# ---- Build it
dbt run --select monthly_channel_revenue

# ---- Generate the docs site
dbt docs generate --static

