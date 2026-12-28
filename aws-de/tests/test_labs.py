"""Runs every lab from start to finish. Each lab stops with an error if a number is wrong.  pytest -q tests"""
import pathlib, subprocess, sys
import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
LABS = sorted((ROOT / "labs").glob("lab*.py"))


def test_there_are_sixteen_labs():
    assert len(LABS) == 16


@pytest.mark.parametrize("lab", LABS, ids=lambda p: p.stem)
def test_lab(lab):
    r = subprocess.run([sys.executable, str(lab)], capture_output=True, text=True, timeout=300)
    assert r.returncode == 0, r.stdout[-1500:] + r.stderr[-1500:]
    assert "[PASS]" in r.stdout and "[FAIL]" not in r.stdout
