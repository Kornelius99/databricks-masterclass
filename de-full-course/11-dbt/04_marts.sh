# dbt for Data Engineers · Module 4: Intermediate models and marts: facts, dimensions, grain, and a star schema
# The code from the video, in the order it is shown.

# ---- Build the marts
dbt build --select int_order_lines+

