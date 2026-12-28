# dbt for Data Engineers · Module 8: Production: environments, selectors, slim CI with state:modified, orchestration, checklist
# The code from the video, in the order it is shown.

# ---- Build production
dbt build --target prod

# ---- Save production's state
mkdir -p prod_state && cp target/manifest.json prod_state/

# ---- What does this change affect?
dbt ls --select state:modified+ --state prod_state

# ---- Slim CI: build and test only that
dbt build --select state:modified+ --state prod_state

