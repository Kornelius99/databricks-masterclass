"""Nightly regression: run the golden set against the real tables. Fails the job on any wrong answer."""
import os
import sys

here = os.path.dirname(os.path.abspath(__file__)) if "__file__" in globals() else os.getcwd()
sys.path.insert(0, os.path.join(here, "..", "src"))

from assistant.pipeline import main  # noqa: E402

catalog, planner = sys.argv[1], (sys.argv[2] if len(sys.argv) > 2 else "rules")
main(["--catalog", catalog, "--planner", planner])
