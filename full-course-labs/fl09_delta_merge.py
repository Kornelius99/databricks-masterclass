"""Lakehouse Lab · Data Engineering Full Course · FL09
Delta Lake on ShopFlow: daily MERGE, history, time travel, restore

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

# %% Day 0: create the Delta table
from delta.tables import DeltaTable
from shop import load
t = load(spark)
t["orders"].write.format("delta").mode("overwrite").save("delta/orders")
tbl = DeltaTable.forPath(spark, "delta/orders")
spark.read.format("delta").load("delta/orders").groupBy("status").count().orderBy("status").show()

# %% Day 1: the change file
cur = spark.read.format("delta").load("delta/orders")
pend = [r.order_id for r in cur.filter("status = 'pending'").orderBy("order_id").limit(30).collect()]
comp = [r.order_id for r in cur.filter("status = 'completed'").orderBy("order_id").limit(5).collect()]
changes = spark.createDataFrame(
    [(oid, None, None, "completed", None) for oid in pend] +
    [(oid, None, None, "returned", None) for oid in comp] +
    [(5000 + k, 42, "2025-12-01 10:00:00", "pending", "web") for k in range(1, 11)],
    "order_id int, customer_id int, order_ts string, status string, channel string").withColumn("order_ts", F.to_timestamp("order_ts"))
print("change rows", changes.count(), "| updates", len(pend) + len(comp), "| new", 10)

# %% MERGE: update status, insert new orders
(tbl.alias("t").merge(changes.alias("c"), "t.order_id = c.order_id")
    .whenMatchedUpdate(set={"status": "c.status"})                 # update only what changed, keep the rest
    .whenNotMatchedInsertAll()
    .execute())
m = tbl.history(1).select("operationMetrics").first()[0]
print({k: m[k] for k in ["numTargetRowsUpdated", "numTargetRowsInserted", "numOutputRows"]})
spark.read.format("delta").load("delta/orders").groupBy("status").count().orderBy("status").show()

# %% Run it again: MERGE is idempotent
before = spark.read.format("delta").load("delta/orders").count()
(tbl.alias("t").merge(changes.alias("c"), "t.order_id = c.order_id")
    .whenMatchedUpdate(set={"status": "c.status"}).whenNotMatchedInsertAll().execute())
after = spark.read.format("delta").load("delta/orders").count()
print(f"rows before {before} | after re-run {after} | duplicates created {after - before}")

# %% Day 2: a bad load
bad = spark.read.format("delta").load("delta/orders").withColumn("status", F.lit("cancelled"))
bad.write.format("delta").mode("overwrite").save("delta/orders")      # a bug: every order cancelled
spark.read.format("delta").load("delta/orders").groupBy("status").count().show()
tbl.history().select("version", "operation").orderBy("version").show()

# %% Time travel, then RESTORE
good_version = 2
yesterday = spark.read.format("delta").option("versionAsOf", good_version).load("delta/orders")
print("version", good_version, "completed orders:", yesterday.filter("status = 'completed'").count())
tbl.restoreToVersion(good_version)
now = spark.read.format("delta").load("delta/orders")
print("after restore:", now.count(), "rows |", now.filter("status = 'completed'").count(), "completed")
tbl.history(1).select("version", "operation").show()
