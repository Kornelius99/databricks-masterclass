# DevOps for Data Engineering · Module 6: Continuous integration: make ci, GitHub Actions, OIDC and slim CI for dbt
# The code from the video, in the order it is shown.

# ---- make ci: red
make ci

# ---- make fmt, then look at the diff
make fmt
git diff --stat

# ---- make ci: green
make ci

# ---- The slim CI command
# (shown, not run) Shown in the video, not run.
# # download the manifest.json from the last production run
# aws s3 cp s3://shopflow-dbt-artifacts/prod/manifest.json prod-artifacts/   # or az storage blob download
# 
# dbt build \
#   --select state:modified+ \
#   --defer --state prod-artifacts \
#   --target ci                      # schema: ci_pr_<number>

