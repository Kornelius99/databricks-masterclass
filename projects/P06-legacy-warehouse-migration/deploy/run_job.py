"""Databricks job entry point: `run_job.py migrate ...` or `run_job.py recon ...`.
On Databricks the JDBC URL (with user and password) comes from a secret scope, never from the job definition."""
import os
import sys

here = os.path.dirname(os.path.abspath(__file__)) if "__file__" in globals() else os.getcwd()
sys.path.insert(0, os.path.join(here, "..", "src"))

step, args = sys.argv[1], sys.argv[2:]
if "--jdbc-secret" in args:                       # --jdbc-secret scope/key  ->  --jdbc-url <secret value>
    i = args.index("--jdbc-secret")
    scope, key = args[i + 1].split("/")
    from pyspark.dbutils import DBUtils           # type: ignore  # only exists on Databricks
    from pyspark.sql import SparkSession
    url = DBUtils(SparkSession.getActiveSession()).secrets.get(scope, key)
    args = args[:i] + ["--jdbc-url", url] + args[i + 2:]

if step == "migrate":
    from migration.migrate import main
else:
    from migration.recon import main
main(args)
