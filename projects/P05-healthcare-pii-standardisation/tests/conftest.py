import os, sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
from health.generate import generate      # noqa: E402
from health.lake import Lake, get_spark   # noqa: E402
from health import pipeline               # noqa: E402

TEST_PEPPER = "test-only-pepper-not-a-real-secret"


@pytest.fixture(scope="session")
def built(tmp_path_factory):
    base = tmp_path_factory.mktemp("health")
    landing, root = str(base / "landing"), str(base / "lakehouse")
    truth = generate(landing, seed=9)
    lake = Lake(get_spark("health-tests"), root=root)
    result = pipeline.run(lake, landing, TEST_PEPPER)
    return {"lake": lake, "truth": truth, "result": result, "pepper": TEST_PEPPER}
