"""Run each Part 1 gap lesson as a script and check the numbers quoted in the video."""
import importlib.util, pathlib, subprocess, sys
import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1] / "part1-learn"


def run(lesson, tmp_path):
    p = subprocess.run([sys.executable, str(ROOT / lesson / "lesson.py")], cwd=tmp_path,
                       capture_output=True, text=True, timeout=900)
    assert p.returncode == 0, p.stderr[-2000:]
    return p.stdout


def test_d01_platform(tmp_path):
    out = run("M04-databricks-platform/D01-platform", tmp_path)
    assert "spark_catalog" in out
    assert "|UK     |165.50 |" in out and "|India  |80.00  |" in out
    assert "format:   delta" in out and "files:    3" in out


def test_d02_three_clouds(tmp_path):
    out = run("M04-databricks-platform/D02-three-clouds", tmp_path)
    assert out.count("raw rows, silver rows: (6, 4)") == 2   # idempotent: same answer twice
    assert "|  -10.0|" not in out                             # negative amount filtered out
    for cloud in ("abfss://", "s3://", "gs://"):
        assert cloud in out


@pytest.mark.skipif(importlib.util.find_spec("mlflow") is None or importlib.util.find_spec("sklearn") is None,
                    reason="pip install -r requirements-ml.txt")
def test_d03_mlflow(tmp_path):
    out = run("M07-security-and-mlflow/D03-mlflow", tmp_path)
    assert "0.751" in out and "0.680" in out
    assert "champion -> 2" in out
    assert "actual churners in test: 129" in out
    assert "|     103271|" in out and "0.692" in out
