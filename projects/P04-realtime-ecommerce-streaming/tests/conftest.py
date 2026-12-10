import os, sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
from orders_rt.generate import deliver, generate   # noqa: E402
from orders_rt.lake import Lake, get_spark          # noqa: E402
from orders_rt import pipeline                      # noqa: E402


@pytest.fixture(scope="session")
def built(tmp_path_factory):
    """Files arrive in two waves; the job is stopped in between and restarts from its checkpoints."""
    base = tmp_path_factory.mktemp("shop")
    outbox, landing, root = str(base / "outbox"), str(base / "landing"), str(base / "lakehouse")
    cps = os.path.join(root, "_checkpoints")
    truth = generate(outbox, ticks=12, orders=180, seed=5)
    lake = Lake(get_spark("streaming-tests"), root=root)
    deliver(outbox, landing, truth["files"][:6])
    first = pipeline.run(lake, landing, cps)
    deliver(outbox, landing, truth["files"][6:])
    second = pipeline.run(lake, landing, cps)
    return {"lake": lake, "landing": landing, "cps": cps, "truth": truth, "runs": [first, second]}
