import os, sys
from datetime import date

import pytest

os.environ["MLFLOW_DISABLE_TELEMETRY"] = "true"
os.environ["DO_NOT_TRACK"] = "true"
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
from churn import monitor, pipeline, score   # noqa: E402
from churn.generate import generate         # noqa: E402
from churn.lake import Lake, get_spark      # noqa: E402


@pytest.fixture(scope="session")
def built(tmp_path_factory):
    """Two monthly runs, as in production: 1 Nov (labels known to 31 Oct), then 1 Dec."""
    base = tmp_path_factory.mktemp("churn")
    truth = generate(str(base / "landing"))
    lake = Lake(get_spark("churn-tests"), root=str(base / "lakehouse"))
    uri = f"sqlite:///{base}/mlflow.db"
    nov = pipeline.run(lake, str(base / "landing"), date(2026, 11, 1), uri)
    dec = pipeline.run(lake, str(base / "landing"), date(2026, 12, 1), uri)   # also writes Nov labels (known to 30 Nov)
    return {"lake": lake, "truth": truth, "uri": uri, "nov": nov, "dec": dec, "base": base,
            "backtest_nov": monitor.backtest(lake, date(2026, 11, 1))}
