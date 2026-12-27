"""Lakehouse Lab · Data Engineering Full Course · FL10
Streaming ShopFlow orders: micro-batches, checkpoints, watermark, windowed revenue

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

# %% Simulate order files landing
from shop import load
t = load(spark)
rev = (t["orders"].filter("status = 'completed'").join(t["order_items"], "order_id").join(t["products"], "product_id")
       .groupBy("order_id", "order_ts").agg(F.round(F.sum(F.col("quantity") * F.col("unit_price") * (1 - F.col("discount_pct") / 100)), 2).alias("amount")))
nov = rev.filter("order_ts >= '2024-11-01' AND order_ts < '2024-12-01'").orderBy("order_ts").collect()
os.makedirs("landing", exist_ok=True)
def land(rows, name):
    spark.createDataFrame(rows, rev.schema).coalesce(1).write.mode("overwrite").json(f"tmp_{name}")
    f = [x for x in os.listdir(f"tmp_{name}") if x.endswith(".json")][0]
    shutil.move(f"tmp_{name}/{f}", f"landing/{name}.json"); shutil.rmtree(f"tmp_{name}")
for w, lo, hi in [(1, 1, 8), (2, 8, 15), (3, 15, 22), (4, 22, 31)]:       # one file per week
    land([r for r in nov if lo <= r.order_ts.day < hi], f"week_{w}")
print("completed orders in November:", len(nov), "| landed files:", sorted(os.listdir("landing")))

# %% readStream → daily windows → Delta
schema = "order_id int, order_ts timestamp, amount double"
def run():
    q = (spark.readStream.schema(schema).option("maxFilesPerTrigger", 1).json("landing")
         .withWatermark("order_ts", "2 days")
         .groupBy(F.window("order_ts", "1 day")).agg(F.count("*").alias("orders"), F.round(F.sum("amount"), 2).alias("revenue"))
         .writeStream.format("delta").outputMode("append").option("checkpointLocation", "chk/hourly")
         .trigger(availableNow=True).start("delta/hourly"))
    q.awaitTermination()
    return [p["numInputRows"] for p in q.recentProgress if p["numInputRows"] > 0]
print("rows read per micro-batch:", run())

# %% Run again with no new files: nothing is re-read
print("rows read on the second run:", run() or "none")
print("checkpoint folders:", sorted(os.listdir("chk/hourly")))

# %% Windows written so far (append mode)
h = spark.read.format("delta").load("delta/hourly")
h.select(F.date_format("window.start", "MM-dd").alias("day"), "orders", "revenue").orderBy("day").show(3)
print("windows written", h.count(), "| last day written", h.agg(F.max("window.start")).first()[0].date(),
      "| orders in them", h.agg(F.sum("orders")).first()[0], "of", len(nov))

# %% A late order, and a very late one
from datetime import datetime
late = [(90001, datetime(2024, 11, 29, 23, 40), 50.0),     # 29 Nov order, a bit late: its day is still open
        (90002, datetime(2024, 11, 10, 8, 15), 75.0),      # 10 Nov order, 3 weeks late: its day is closed
        (90003, datetime(2024, 12, 3, 9, 0), 20.0)]        # a 3 Dec order moves the watermark on
land(late, "batch_3"); run()
h = spark.read.format("delta").load("delta/hourly")
h.filter("window.start >= '2024-11-28'").select(F.date_format("window.start", "MM-dd").alias("day"), "orders", "revenue").orderBy("day").show()
w10 = h.filter("window.start = '2024-11-10'").select("orders", "revenue").first()
src = [r for r in nov if r.order_ts.day == 10]
print(f"10 Nov window: {w10.orders} orders, {w10.revenue} | source file had {len(src)} orders, {round(sum(r.amount for r in src), 2)}")
