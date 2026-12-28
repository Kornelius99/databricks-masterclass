# Databricks Data Engineer Associate Exam Prep · Section 5: CI/CD: Git folders and Databricks Asset Bundles, dev and prod targets
# The code from the video, in the order it is shown.

# ---- The bundle commands
# (shown, not run) Shown, not run: needs the Databricks CLI and a workspace.
# databricks bundle validate             # check the YAML
# databricks bundle deploy -t dev        # deploy to your dev target
# databricks bundle run -t dev daily_orders
# # in CI (GitHub Actions / Azure DevOps), after tests pass on main:
# databricks bundle deploy -t prod

