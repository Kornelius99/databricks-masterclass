# Python for Data (pandas) · Module 8: Build a production-style ETL pipeline
# The code from the video, in the order it is shown.

# ---- Logging, not print
import logging, time
from pathlib import Path
import pandas as pd

class PrintHandler(logging.Handler):      # (just so logs show on screen here)
    def emit(self, record): print(self.format(record))

log = logging.getLogger("shopflow_etl")
log.setLevel(logging.INFO); log.handlers = [PrintHandler()]
log.handlers[0].setFormatter(logging.Formatter("%(asctime)s %(levelname)-7s %(message)s", "%H:%M:%S"))

log.info("pipeline starting")
log.warning("this is what a warning looks like")

# ---- Extract: read with an explicit schema
SRC = Path(".")

def extract(src=SRC):
    t0 = time.perf_counter()
    data = {
        "orders": pd.read_csv(src / "orders.csv", parse_dates=["order_ts"],
                              dtype={"order_id": "int64", "customer_id": "int64"}),
        "items": pd.read_csv(src / "order_items.csv"),
        "products": pd.read_csv(src / "products.csv"),
        "customers": pd.read_csv(src / "customers.csv",
                                 usecols=["customer_id", "country"]),
    }
    for name, df in data.items():
        log.info("extracted %-9s %6d rows", name, len(df))
    log.info("extract took %.2fs", time.perf_counter() - t0)
    return data

raw = extract()

# ---- Transform: pure function, clear grain
def transform(d):
    lines = (d["items"]
        .merge(d["products"], on="product_id", how="left", validate="many_to_one")
        .merge(d["orders"], on="order_id", how="inner", validate="many_to_one")
        .merge(d["customers"], on="customer_id", how="left", validate="many_to_one"))
    lines = lines[lines["status"] == "completed"]
    lines = lines.assign(
        sales_date=lines["order_ts"].dt.date,
        revenue=lines["quantity"] * lines["unit_price"] * (1 - lines["discount_pct"]))
    return (lines.groupby(["sales_date", "country", "category"], as_index=False)
                 .agg(orders=("order_id", "nunique"), units=("quantity", "sum"),
                      revenue=("revenue", "sum"))
                 .round({"revenue": 2}))

daily = transform(raw)
print(daily.shape); daily.tail(3)

# ---- Validate: data checks before publishing
class DataQualityError(Exception):
    pass

def validate(daily, d):
    checks = {
        "not empty": len(daily) > 0,
        "no null keys": daily[["sales_date", "country", "category"]].notna().all().all(),
        "grain is unique": not daily.duplicated(["sales_date", "country", "category"]).any(),
        "revenue >= 0": (daily["revenue"] >= 0).all(),
        "units reconcile": daily["units"].sum() == d["items"].merge(
            d["orders"], on="order_id").query("status == 'completed'")["quantity"].sum(),
    }
    for name, ok in checks.items():
        log.info("check %-16s %s", name, "PASS" if ok else "FAIL")
    failed = [n for n, ok in checks.items() if not ok]
    if failed:
        raise DataQualityError(f"failed checks: {failed}")

validate(daily, raw)

# ---- Load: partitioned Parquet, overwrite per partition
import shutil
OUT = Path("out/warehouse/daily_sales")

def load(daily, out=OUT):
    df = daily.assign(month=pd.to_datetime(daily["sales_date"]).dt.strftime("%Y-%m"))
    for month, part in df.groupby("month"):
        target = out / f"month={month}"
        shutil.rmtree(target, ignore_errors=True)        # replace, never append
        target.mkdir(parents=True)
        part.drop(columns="month").to_parquet(target / "part-0.parquet", index=False)
    log.info("loaded %d rows into %d partitions", len(df), df["month"].nunique())

load(daily)
print(sorted(p.name for p in OUT.iterdir())[-3:])

# ---- run(): wire it up, then run it twice
def run():
    t0 = time.perf_counter()
    d = extract(); daily = transform(d); validate(daily, d); load(daily)
    log.info("pipeline finished in %.1fs", time.perf_counter() - t0)

log.setLevel(logging.WARNING)            # keep the screen quiet for the demo
run(); run()
log.setLevel(logging.INFO)

check = pd.read_parquet(OUT)
print(len(check), "rows,", round(check["revenue"].sum(), 2), "revenue after two runs")

# ---- Bad data arrives: the pipeline refuses to publish
log.setLevel(logging.WARNING); bad = extract(); log.setLevel(logging.INFO)
bad["items"].loc[2, "quantity"] = -50       # corrupt a line of completed order 2
try:
    validate(transform(bad), bad)
    load(transform(bad))
except DataQualityError as e:
    log.error("NOT published: %s", e)

# ---- Tests: pytest for the pure transform
test_code = """
import pandas as pd
from etl_demo import transform

def tiny():
    return {
        "orders": pd.DataFrame({"order_id": [1, 2], "customer_id": [10, 10],
            "order_ts": pd.to_datetime(["2025-01-01 09:00", "2025-01-01 18:00"]),
            "status": ["completed", "cancelled"]}),
        "items": pd.DataFrame({"order_id": [1, 1, 2], "product_id": [7, 7, 7],
            "quantity": [2, 1, 5], "discount_pct": [0.0, 0.5, 0.0]}),
        "products": pd.DataFrame({"product_id": [7], "unit_price": [10.0],
                                  "category": ["Books"]}),
        "customers": pd.DataFrame({"customer_id": [10], "country": ["UK"]}),
    }

def test_one_row_per_grain_and_correct_revenue():
    out = transform(tiny())
    assert len(out) == 1
    assert out.loc[0, "orders"] == 1          # unique orders, not lines
    assert out.loc[0, "units"] == 3           # cancelled order excluded
    assert out.loc[0, "revenue"] == 25.0      # 2*10 + 1*10*0.5
"""
import subprocess, sys, textwrap
# out/tests/etl_demo.py contains the transform() function from earlier
Path("out/tests/test_etl.py").write_text(textwrap.dedent(test_code))
r = subprocess.run([sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider", "out/tests"],
                   capture_output=True, text=True)
print(r.stdout.strip().splitlines()[-1])

# ---- Scheduling it: cron or an orchestrator
# (shown, not run) Shown in the video, not run.
# # cron: every day at 02:15 UTC
# # 15 2 * * *  cd /opt/shopflow && .venv/bin/python -m shopflow_etl >> etl.log 2>&1
# 
# # Airflow (simplified)
# from airflow.decorators import dag, task
# import pendulum
# 
# @dag(schedule="15 2 * * *", start_date=pendulum.datetime(2025, 1, 1, tz="UTC"),
#      catchup=False, default_args={"retries": 3})
# def shopflow_daily_sales():
#     @task
#     def run_pipeline():
#         from shopflow_etl import run
#         run()
#     run_pipeline()
# 
# shopflow_daily_sales()

