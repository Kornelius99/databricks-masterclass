# dbt for Data Engineers · Module 3: Tests: generic and singular data tests, severity, unit tests, and dbt build
# The code from the video, in the order it is shown.

# ---- dbt test
dbt test

# ---- dbt test again
dbt test

# ---- Run the unit test
dbt test --select int_order_lines

# ---- The unit test catches it
dbt test --select int_order_lines

# ---- dbt build
dbt build

