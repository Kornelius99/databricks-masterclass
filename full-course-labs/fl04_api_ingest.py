"""Lakehouse Lab · Data Engineering Full Course · FL04
Ingest a paginated orders API: pages, retries, bronze files, a watermark

Run from this folder with PySpark 4 + delta-spark (pip install pyspark delta-spark).
Each "# %%" block is one slide of the video; outputs in the video come from running exactly this code.
"""
import os, sys, json, shutil, glob, time
from pyspark.sql import SparkSession, functions as F
from delta import configure_spark_with_delta_pip
from delta.tables import DeltaTable
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
DATA = os.path.join(HERE, "..", "datasets", "shopflow", "csv")
os.makedirs(os.path.join(HERE, "work"), exist_ok=True); os.chdir(os.path.join(HERE, "work"))   # lab outputs go to ./work
spark = configure_spark_with_delta_pip(SparkSession.builder.appName("lakehouse-lab")
        .config("spark.sql.extensions", "io.delta.sql.DeltaSparkSessionExtension")
        .config("spark.sql.catalog.spark_catalog", "org.apache.spark.sql.delta.catalog.DeltaCatalog")).getOrCreate()

# %% The mock API (simulation)
import csv, json, random, time
ORDERS = list(csv.DictReader(open(f"{DATA}/orders.csv")))
ITEMS = {}
for r in csv.DictReader(open(f"{DATA}/order_items.csv")):
    ITEMS.setdefault(r["order_id"], []).append({"product_id": int(r["product_id"]), "qty": int(r["quantity"])})
rng = random.Random(7)                                     # fixed seed: the same failures every run
CALLS = {"n": 0}

def get_orders(page, since_id=0, page_size=500):
    """Simulated GET /orders?page=&since_id=  (fails ~20% of the time, like a busy API)."""
    CALLS["n"] += 1
    if rng.random() < 0.2: raise ConnectionError("503 Service Unavailable")
    rows = [o for o in ORDERS if int(o["order_id"]) > since_id]
    chunk = rows[(page - 1) * page_size: page * page_size]
    return {"page": page, "has_more": page * page_size < len(rows),
            "results": [{"order_id": int(o["order_id"]), "status": o["status"], "channel": o["channel"] or None,
                         "order_ts": o["order_ts"], "customer": {"id": int(o["customer_id"]) if o["customer_id"] else None},
                         "items": ITEMS.get(o["order_id"], [])} for o in chunk]}
print(json.dumps(get_orders(1, page_size=1), indent=1)[:400])

# %% Retry with exponential backoff
def call_with_retry(fn, *args, tries=5, base=0.01, **kw):
    for attempt in range(1, tries + 1):
        try:
            return fn(*args, **kw)
        except ConnectionError as e:
            if attempt == tries: raise
            wait = base * 2 ** (attempt - 1)           # 1x, 2x, 4x, 8x (tiny here; seconds in real life)
            print(f"  attempt {attempt} failed ({e}), retrying in {wait:.2f}s")
            time.sleep(wait)

# %% Follow every page and land raw JSON in bronze
import os
def ingest(since_id=0, run="run1"):
    os.makedirs(f"bronze/{run}", exist_ok=True); page, total = 1, 0
    while True:
        body = call_with_retry(get_orders, page, since_id=since_id)
        with open(f"bronze/{run}/page_{page:03}.json", "w") as f: json.dump(body, f)   # raw, untouched
        total += len(body["results"])
        if not body["has_more"]: break
        page += 1
    return page, total

CALLS["n"] = 0
pages, total = ingest()
print(f"pages {pages} | orders {total} | API calls {CALLS['n']} (retries {CALLS['n'] - pages})")

# %% Flatten bronze with Spark
b = spark.read.option("multiLine", True).json("bronze/run1/*.json")
orders = b.select(F.explode("results").alias("o")).select("o.order_id", "o.status", "o.channel",
          F.to_timestamp("o.order_ts").alias("order_ts"), F.col("o.customer.id").alias("customer_id"), "o.items")
lines = orders.select("order_id", F.explode("items").alias("i")).select("order_id", "i.product_id", "i.qty")
print("orders", orders.count(), "| distinct", orders.select("order_id").distinct().count(), "| lines", lines.count())
orders.drop("items").show(3)

# %% Next run: only new orders (watermark)
watermark = orders.agg(F.max("order_id")).first()[0]
ORDERS += [{"order_id": str(5000 + k), "customer_id": "7", "order_ts": "2025-01-01 09:00:00", "status": "completed",
            "channel": "web"} for k in range(1, 26)]           # 25 new orders arrive overnight
CALLS["n"] = 0
pages, total = ingest(since_id=watermark, run="run2")
print(f"watermark {watermark} | new orders fetched {total} in {pages} page(s), {CALLS['n']} call(s)")
