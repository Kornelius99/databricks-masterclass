import os, shutil, sys

import pytest

HERE = os.path.dirname(__file__)
sys.path.insert(0, os.path.join(HERE, "..", "src"))
from fleet import config, pipeline, replicate   # noqa: E402
from fleet.generate import generate             # noqa: E402
from fleet.lake import get_spark                # noqa: E402

CONFIG_DIR = os.path.join(HERE, "..", "config")


@pytest.fixture(scope="session")
def built(tmp_path_factory):
    base = tmp_path_factory.mktemp("fleet")
    os.environ["FLEET_ROOT"] = str(base)
    truth = generate(str(base / "outbox"), hours=48)
    env = config.load("local", CONFIG_DIR)
    os.makedirs(env.landing)
    spark = get_spark("fleet-tests")
    src, dst = pipeline.lake_for(env, spark), pipeline.lake_for(env, spark, secondary=True)
    runs, reps = [], []
    for part in (truth["files"][:24], truth["files"][24:]):           # day 1 arrives, then day 2
        for n in part:
            shutil.copy(base / "outbox" / n, os.path.join(env.landing, n))
        runs.append(pipeline.run(src, env.landing))
        reps.append(replicate.replicate_all(src, dst))
    return {"env": env, "src": src, "dst": dst, "truth": truth, "runs": runs, "reps": reps, "base": base}
