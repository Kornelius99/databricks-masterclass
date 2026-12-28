# DevOps for Data Engineering · Module 3: Automated code quality: ruff, sqlfluff and pre-commit hooks
# The code from the video, in the order it is shown.

# ---- ruff check: find the problems
ruff check shopflow/load.py

# ---- ruff --fix and ruff format
ruff check --fix shopflow/load.py
ruff format shopflow/load.py
ruff check shopflow/load.py
cat shopflow/load.py

# ---- sqlfluff lint, then fix
sqlfluff lint models/stg_orders.sql
sqlfluff fix models/stg_orders.sql
cat models/stg_orders.sql

# ---- Install the hooks, commit the clean code
pre-commit install
git add .
git commit -m "Add loader, staging model and quality tooling"

# ---- The commit is blocked
git add shopflow/refunds.py
git commit -m "Add refund total"

