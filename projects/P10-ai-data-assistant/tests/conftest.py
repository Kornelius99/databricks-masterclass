import os, sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
from assistant import evaluate, generate, semantic   # noqa: E402
from assistant.assistant import Assistant             # noqa: E402
from assistant.lake import Lake, get_spark            # noqa: E402
from assistant.planner import RulePlanner             # noqa: E402

TABLES = ("fact_order_lines", "dim_product", "dim_store", "dim_customer")


@pytest.fixture(scope="session")
def env(tmp_path_factory):
    base = tmp_path_factory.mktemp("assistant")
    truth = generate.generate(str(base / "landing"))
    lake = Lake(get_spark("assistant-tests"), root=str(base / "lakehouse"))
    generate.load(lake, str(base / "landing"))
    for t in TABLES:                                  # locally the tables are temp views; on Databricks, catalog.schema.table
        lake.read(t).createOrReplaceTempView(t)
    m = semantic.load()
    values = semantic.dimension_values(lake.spark, m, lambda t: t)
    golden = evaluate.load_golden()
    return {"lake": lake, "m": m, "values": values, "golden": golden, "truth": truth, "today": golden["today"]}


@pytest.fixture(scope="session")
def assistant(env):
    return Assistant(env["lake"], env["m"], env["values"], RulePlanner(env["m"], env["values"], env["today"]))
