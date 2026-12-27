"""Lakehouse Lab · Data Engineering Full Course · FL16
Unit tests for ShopFlow transforms: tiny inputs, exact expectations, a bug caught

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

# %% The transforms, as plain functions
from pyspark.sql import Window
def line_revenue(items, products):
    return (items.join(products, "product_id")
            .withColumn("revenue", F.round(F.col("quantity") * F.col("unit_price") * (1 - F.col("discount_pct") / 100), 2)))

def latest_per_order(orders):
    w = Window.partitionBy("order_id").orderBy(F.desc("loaded_at"))
    return orders.withColumn("rn", F.row_number().over(w)).filter("rn = 1").drop("rn")

def clean_channel(orders):
    return orders.withColumn("channel", F.coalesce(F.lower(F.trim("channel")), F.lit("unknown")))

# %% A tiny test helper and runner
def assert_rows(df, expected, cols):
    got = sorted(tuple(r[c] for c in cols) for r in df.select(*cols).collect())
    assert got == sorted(expected), f"\n    expected {sorted(expected)}\n    got      {got}"

TESTS = []
def test(fn): TESTS.append(fn); return fn
def run_tests():
    for fn in TESTS:
        try: fn(); print(f"PASS  {fn.__name__}")
        except AssertionError as e: print(f"FAIL  {fn.__name__}{e}")

# %% Tests: normal case, edge cases, nulls
P = spark.createDataFrame([(1, 25.0), (2, 89.0)], "product_id int, unit_price double")
@test
def test_revenue_applies_percent_discount():
    items = spark.createDataFrame([(1, 1, 2, 0.0), (1, 2, 1, 10.0)], "order_id int, product_id int, quantity int, discount_pct double")
    assert_rows(line_revenue(items, P), [(1, 50.0), (2, 80.1)], ["product_id", "revenue"])
@test
def test_latest_version_wins():
    o = spark.createDataFrame([(7, "pending", "2025-01-01"), (7, "completed", "2025-01-02"), (8, "web", "2025-01-01")],
                              "order_id int, status string, loaded_at string")
    assert_rows(latest_per_order(o), [(7, "completed"), (8, "web")], ["order_id", "status"])
@test
def test_channel_cleaned_and_null_is_unknown():
    o = spark.createDataFrame([(1, " Web "), (2, None), (3, "MOBILE")], "order_id int, channel string")
    assert_rows(clean_channel(o), [(1, "web"), (2, "unknown"), (3, "mobile")], ["order_id", "channel"])
run_tests()

# %% A teammate's 'small refactor'
def line_revenue(items, products):                         # "simplified"
    return (items.join(products, "product_id")
            .withColumn("revenue", F.round(F.col("quantity") * F.col("unit_price") * (1 - F.col("discount_pct")), 2)))
def latest_per_order(orders):                             # "no need for a window"
    return orders.dropDuplicates(["order_id"])
run_tests()

# %% What the bugs would have done to real ShopFlow data
from shop import load
t = load(spark)
items = t["order_items"].join(t["orders"].filter("status = 'completed'").select("order_id"), "order_id")
bad = line_revenue(items, t["products"]).agg(F.sum("revenue")).first()[0]
print(f"refactored revenue {bad:,.2f}  vs correct 1,869,420.62")
print("lines with a discount:", t["order_items"].filter("discount_pct > 0").count(), "of", t["order_items"].count())
