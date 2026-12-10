import os, sys
from datetime import date

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
from retail.generate import generate          # noqa: E402
from retail.lake import Lake, get_spark       # noqa: E402
from retail import pipeline                   # noqa: E402

START, DAYS = date(2026, 11, 2), 3


@pytest.fixture(scope="session")
def built(tmp_path_factory):
    """Generate 3 days of planted-problem data and run the whole pipeline once."""
    base = tmp_path_factory.mktemp("retail")
    landing, root = str(base / "landing"), str(base / "lakehouse")
    planted = generate(landing, START, DAYS, orders_per_day=600, seed=7)
    lake = Lake(get_spark("retail-tests"), root=root)
    pipeline.load_reference(lake, landing)
    results = [pipeline.run_day(lake, landing, d) for d in pipeline.available_days(landing)]
    return {"lake": lake, "landing": landing, "planted": planted, "results": results}
