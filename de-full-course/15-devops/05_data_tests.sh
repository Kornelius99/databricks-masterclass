# DevOps for Data Engineering · Module 5: Testing the data: dbt tests, unit tests, severity and model contracts
# The code from the video, in the order it is shown.

# ---- dbt build: models + tests together
dbt build

# ---- dbt build again
dbt build

# ---- The contract stops it
dbt build --select fct_orders

