"""Lakehouse Lab · Data Engineering Full Course · FL13
SCD Type 2 on ShopFlow customers with Delta MERGE, and an as-of join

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

# %% Day 0: the dimension, one current row per customer
from shop import load
t = load(spark)
dim0 = (t["customers"].select("customer_id", "country", "segment")
        .withColumn("valid_from", F.lit("2023-01-01").cast("date")).withColumn("valid_to", F.lit(None).cast("date"))
        .withColumn("is_current", F.lit(True)))
dim0.write.format("delta").mode("overwrite").save("delta/dim_customer")
dim = DeltaTable.forPath(spark, "delta/dim_customer")
dim.toDF().filter("customer_id IN (1, 2, 3)").show()

# %% Day 1's customer feed
feed = spark.createDataFrame([
    (1, "Germany", "business"),      # segment change
    (2, "Spain",   "consumer"),      # moved country
    (3, "USA",     "consumer"),      # re-sent, nothing changed
    (501, "India", "consumer"),      # brand new customer
], "customer_id int, country string, segment string").withColumn("as_of", F.lit("2024-10-01").cast("date"))
feed.show()

# %% One MERGE: close the old version, insert the new
cur = dim.toDF().filter("is_current")
changed = (feed.alias("f").join(cur.alias("c"), "customer_id")
           .filter("f.country <> c.country OR f.segment <> c.segment").select("f.*"))
staged = (changed.withColumn("merge_key", F.lit(None).cast("int"))                       # new version: never matches -> insert
          .unionByName(feed.withColumn("merge_key", F.col("customer_id"))))               # every feed row: matches -> close if changed
(dim.alias("d").merge(staged.alias("s"), "d.customer_id = s.merge_key AND d.is_current")
    .whenMatchedUpdate(condition="d.country <> s.country OR d.segment <> s.segment",
                       set={"is_current": "false", "valid_to": "date_sub(s.as_of, 1)"})
    .whenNotMatchedInsert(values={"customer_id": "s.customer_id", "country": "s.country", "segment": "s.segment",
                                  "valid_from": "s.as_of", "valid_to": "null", "is_current": "true"})
    .execute())
m = dim.history(1).first().operationMetrics
print("rows updated (closed):", m["numTargetRowsUpdated"], "| rows inserted:", m["numTargetRowsInserted"])

# %% The history
dim.toDF().filter("customer_id IN (1, 2, 3, 501)").orderBy("customer_id", "valid_from").show()
d = dim.toDF()
print("rows", d.count(), "| current", d.filter("is_current").count(), "| customers with >1 current row:",
      d.filter("is_current").groupBy("customer_id").count().filter("count > 1").count())

# %% As-of join: each order gets the segment true at the time
orders = t["orders"].filter("status = 'completed' AND customer_id = 1").select("order_id", "customer_id", F.to_date("order_ts").alias("d"))
asof = (orders.join(d, (orders.customer_id == d.customer_id) & (orders.d >= d.valid_from) &
                       (orders.d <= F.coalesce(d.valid_to, F.lit("9999-12-31").cast("date"))))
        .groupBy("segment").count())
current = orders.join(d.filter("is_current"), "customer_id").groupBy("segment").count()
print("as-of (history kept):"); asof.show()
print("current only (type 1 view):"); current.show()
