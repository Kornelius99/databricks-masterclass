"""Lab 6: run the Glue PySpark job that turns messy bronze parcels into clean silver parcels."""
import sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "code"))
import os, subprocess, tempfile
import pyarrow.dataset as ds
from awsde import check, step
import parcelflow as pf

ROOT = pathlib.Path(__file__).resolve().parents[1]
with tempfile.TemporaryDirectory() as tmp:
    step("Bronze: 14 daily CSV files with duplicates, bad rows and a column that appears late")
    for d, rows in pf.by_day(pf.parcels()).items():
        p = pathlib.Path(tmp, "bronze", f"dt={d}"); p.mkdir(parents=True); (p / "parcels.csv").write_bytes(pf.to_csv(rows))
    step("Run glue/silver_parcels_job.py on local Spark 4.1 (Glue 6 also runs Spark 4.1)")
    cmd = [sys.executable, str(ROOT / "glue/silver_parcels_job.py"), "--source", f"{tmp}/bronze", "--target", f"{tmp}/silver", "--quarantine", f"{tmp}/quarantine"]
    for run in (1, 2):
        r = subprocess.run(cmd, capture_output=True, text=True, env=dict(os.environ, PYSPARK_PYTHON=sys.executable))
        if r.returncode: print(r.stderr[-3000:]); raise SystemExit("job failed")
        print(f"   run {run}:", r.stdout.strip().splitlines()[-1])
    read = lambda n: ds.dataset(f"{tmp}/{n}", partitioning="hive", exclude_invalid_files=True).to_table()
    silver, bad = read("silver"), read("quarantine")
    step("Reconcile: every source row is accounted for")
    check("silver rows (the second run did not double them)", silver.num_rows, len(pf.clean_parcels()))
    check("quarantined rows", bad.num_rows, pf.BAD_PRICE + pf.BAD_DEPOT)
    check("source = silver + quarantine + duplicates", len(pf.parcels()), silver.num_rows + bad.num_rows + pf.DUPLICATES)
    print("   reasons:", {k: bad["reason"].to_pylist().count(k) for k in sorted(set(bad["reason"].to_pylist()))})
