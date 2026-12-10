import os, sys
from datetime import date

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
from commission.generate import generate      # noqa: E402
from commission.lake import Lake, get_spark   # noqa: E402
from commission import pipeline               # noqa: E402


@pytest.fixture(scope="session")
def built(tmp_path_factory):
    base = tmp_path_factory.mktemp("telecom")
    landing, root = str(base / "landing"), str(base / "lakehouse")
    planted = generate(landing, date(2026, 10, 5), weeks=8, new_orders_per_week=300, seed=3)
    lake = Lake(get_spark("commission-tests"), root=root)
    first = pipeline.run(lake, landing)
    return {"lake": lake, "landing": landing, "planted": planted, "first": first, "base": base}
