"""Lakehouse Lab · Data Engineering Full Course · FL17
Bad data after a release: detect, triage, trace, fix forward, prevent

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

# %% Version 1 (good) and version 2 (released Monday)
from shop import load
t = load(spark)
def gold_v1(t):
    o = t["orders"].filter("status = 'completed'").withColumn("channel", F.coalesce("channel", F.lit("unknown")))
    return _gold(o, t)
def gold_v2(t):   # release note: "tidy channels, drop junk values"
    o = (t["orders"].filter("status = 'completed'")
         .withColumn("channel", F.lower(F.trim("channel"))).filter(F.col("channel").isin("web", "mobile", "store")))
    return _gold(o, t)
def _gold(o, t):
    return (o.join(t["order_items"], "order_id").join(t["products"], "product_id")
             .groupBy(F.date_format("order_ts", "yyyy-MM").alias("month"), "channel", "category")
             .agg(F.sum((F.col("quantity") * F.col("unit_price") * (1 - F.col("discount_pct") / 100)).cast("decimal(18,4)")).alias("revenue")))
gold_v1(t).write.format("delta").mode("overwrite").save("gold/sales")            # version 0: last good
gold_v2(t).write.format("delta").mode("overwrite").save("gold/sales")            # version 1: Monday's release
print("gold versions:", sorted(r.version for r in DeltaTable.forPath(spark, "gold/sales").history().collect()))

# %% Step 1: confirm it, and size it
tot = lambda v: float(spark.read.format("delta").option("versionAsOf", v).load("gold/sales").agg(F.sum("revenue")).first()[0])
good, now = tot(0), tot(1)
print(f"last good {good:,.2f} | now {now:,.2f} | missing {good - now:,.2f} ({100 * (good - now) / good:.1f}%)")

# %% Step 2: slice by every dimension
a = spark.read.format("delta").option("versionAsOf", 0).load("gold/sales")
b = spark.read.format("delta").option("versionAsOf", 1).load("gold/sales")
for dim in ["month", "category", "channel"]:
    d = (a.groupBy(dim).agg(F.sum("revenue").alias("good")).join(b.groupBy(dim).agg(F.sum("revenue").alias("now")), dim, "left")
         .withColumn("diff", F.round(F.coalesce("now", F.lit(0)) - F.col("good"), 0)).filter("diff != 0"))
    print(f"{dim:8}: {d.count()} values changed", [(r[dim], float(r.diff)) for r in d.orderBy("diff").limit(3).collect()])

# %% Step 3: trace it to the source rows and the code
src = t["orders"].filter("status = 'completed'")
print("completed orders with NULL channel in the source:", src.filter("channel IS NULL").count())
print("v2 filter keeps NULL?", spark.sql("SELECT NULL IN ('web', 'mobile', 'store') AS kept").first().kept)

# %% Step 4: fix forward and republish
def gold_v3(t):   # fix: tidy, then keep NULL/unknown values as 'unknown' instead of dropping them
    o = (t["orders"].filter("status = 'completed'")
         .withColumn("channel", F.lower(F.trim("channel")))
         .withColumn("channel", F.when(F.col("channel").isin("web", "mobile", "store"), F.col("channel")).otherwise("unknown")))
    return _gold(o, t)
gold_v3(t).write.format("delta").mode("overwrite").save("gold/sales")
print(f"after fix {tot(2):,.2f} | last good {good:,.2f} | match: {abs(tot(2) - good) < 0.01}")

# %% Step 5: prevent it — a reconciliation gate
def reconcile_gate(gold_df, t, tolerance=0.001):
    src = float(t["orders"].filter("status = 'completed'").join(t["order_items"], "order_id").join(t["products"], "product_id")
                .agg(F.sum((F.col("quantity") * F.col("unit_price") * (1 - F.col("discount_pct") / 100)).cast("decimal(18,4)"))).first()[0])
    out = float(gold_df.agg(F.sum("revenue")).first()[0])
    ok = abs(src - out) / src <= tolerance
    return f"{'PASS' if ok else 'FAIL'}  source {src:,.2f} vs gold {out:,.2f}"
print("v2:", reconcile_gate(gold_v2(t), t)); print("v3:", reconcile_gate(gold_v3(t), t))
