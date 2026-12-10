"""Entry point for the Databricks job: makes src/ importable, then runs the pipeline."""
import os
import sys

here = os.path.dirname(os.path.abspath(__file__)) if "__file__" in globals() else os.getcwd()
sys.path.insert(0, os.path.join(here, "..", "src"))

from commission.pipeline import main  # noqa: E402

main(sys.argv[1:])
