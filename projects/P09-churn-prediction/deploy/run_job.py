"""Databricks job entry point: run_job.py <catalog.schema> [as_of]. Tracks to the workspace, registers in Unity Catalog."""
import os
import sys

here = os.path.dirname(os.path.abspath(__file__)) if "__file__" in globals() else os.getcwd()
sys.path.insert(0, os.path.join(here, "..", "src"))

from churn import pipeline  # noqa: E402

catalog = sys.argv[1]
args = ["--catalog", catalog, "--landing", f"/Volumes/{catalog.replace('.', '/')}/landing", "--tracking-uri", "databricks"]
if len(sys.argv) > 2 and sys.argv[2]:
    args += ["--as-of", sys.argv[2]]
pipeline.main(args)
