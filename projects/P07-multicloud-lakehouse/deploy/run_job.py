"""Databricks job entry point: `run_job.py pipeline --env aws` or `run_job.py replicate --env aws`."""
import os
import sys

here = os.path.dirname(os.path.abspath(__file__)) if "__file__" in globals() else os.getcwd()
sys.path.insert(0, os.path.join(here, "..", "src"))

step, args = sys.argv[1], sys.argv[2:]
if step == "pipeline":
    from fleet.pipeline import main
else:
    from fleet.replicate import main
main(args)
