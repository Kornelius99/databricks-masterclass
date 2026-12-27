"""Lakehouse Lab · Data Engineering Full Course · FL14
Incremental loads: a watermark column vs Delta Change Data Feed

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

# %% Source table with updated_at, change feed on
from shop import load
t = load(spark)
src = t["orders"].withColumn("updated_at", F.col("order_ts"))
src.write.format("delta").mode("overwrite").option("delta.enableChangeDataFeed", "true").save("delta/orders_src")
S = DeltaTable.forPath(spark, "delta/orders_src")
wm = spark.read.format("delta").load("delta/orders_src").agg(F.max("updated_at")).first()[0]
v0 = S.history(1).first().version
print("rows", spark.read.format("delta").load("delta/orders_src").count(), "| watermark", wm, "| version", v0)

# %% Overnight: 12 changes, three kinds
from datetime import timedelta
new = spark.createDataFrame([(5000 + k, 7, None, "completed", "web") for k in range(1, 9)],
        "order_id int, customer_id int, order_ts timestamp, status string, channel string")
new = new.withColumn("order_ts", F.lit(wm) + F.expr("INTERVAL 1 HOUR")).withColumn("updated_at", F.col("order_ts"))
S.alias("t").merge(new.alias("n"), "t.order_id = n.order_id").whenNotMatchedInsertAll().execute()          # 8 new orders
S.update("order_id IN (5, 6)", {"status": "'completed'", "updated_at": F.lit(wm) + F.expr("INTERVAL 2 HOURS")})  # 2 updates, stamped
S.update("order_id = 7", {"status": "'returned'"})                                         # 1 update, someone forgot updated_at
S.delete("order_id = 8")                                                                   # 1 hard delete
print("source changed: 8 inserts, 3 updates, 1 delete")

# %% Method 1: high-watermark on updated_at
picked = spark.read.format("delta").load("delta/orders_src").filter(F.col("updated_at") > F.lit(wm))
ids = sorted(r.order_id for r in picked.select("order_id").collect())
print("rows picked up:", len(ids), "->", ids)
print("order 7 (update without updated_at) picked up:", 7 in ids, "| order 8 (deleted) visible:", 8 in ids)

# %% Method 2: Change Data Feed from the last version
cdf = (spark.read.format("delta").option("readChangeFeed", "true").option("startingVersion", v0 + 1)
       .load("delta/orders_src").filter("_change_type != 'update_preimage'"))
cdf.groupBy("_change_type").count().orderBy("_change_type").show()
cdf.filter("order_id IN (7, 8)").select("order_id", "status", "_change_type", "_commit_version").show()
v_now = S.history(1).first().version
print("next run starts after version", v_now)

# %% Apply the changes to a target with MERGE
spark.read.format("delta").option("versionAsOf", v0).load("delta/orders_src").write.format("delta").mode("overwrite").save("delta/orders_tgt")
T = DeltaTable.forPath(spark, "delta/orders_tgt")
latest = cdf.withColumn("rn", F.row_number().over(__import__("pyspark.sql.window", fromlist=["Window"]).Window
               .partitionBy("order_id").orderBy(F.desc("_commit_version")))).filter("rn = 1")
(T.alias("t").merge(latest.alias("c"), "t.order_id = c.order_id")
   .whenMatchedDelete(condition="c._change_type = 'delete'")
   .whenMatchedUpdate(set={"status": "c.status", "updated_at": "c.updated_at"})
   .whenNotMatchedInsert(condition="c._change_type != 'delete'",
        values={c: f"c.{c}" for c in ["order_id", "customer_id", "order_ts", "status", "channel", "updated_at"]})
   .execute())
a = spark.read.format("delta").load("delta/orders_src"); b = spark.read.format("delta").load("delta/orders_tgt")
print("source", a.count(), "| target", b.count(), "| rows that differ:", a.exceptAll(b).count() + b.exceptAll(a).count())
