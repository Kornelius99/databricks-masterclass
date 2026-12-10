import os, sys
from datetime import date

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
from banking.generate import generate      # noqa: E402
from banking.lake import Lake, get_spark   # noqa: E402
from banking import pipeline               # noqa: E402


@pytest.fixture(scope="session")
def built(tmp_path_factory):
    """Replay like production: first run sees only the first three days, second run catches up."""
    base = tmp_path_factory.mktemp("bank")
    landing, root = str(base / "landing"), str(base / "lakehouse")
    planted = generate(landing, date(2026, 11, 2), days=10, txns_per_day=200, seed=7)
    lake = Lake(get_spark("banking-tests"), root=root)
    early = pipeline.run(lake, landing, through=date(2026, 11, 4))
    early_recon = lake.read("gold_recon").where("status != 'matched'").toPandas()
    rest = pipeline.run(lake, landing)
    return {"lake": lake, "landing": landing, "planted": planted, "runs": [early, rest], "early_recon": early_recon}
