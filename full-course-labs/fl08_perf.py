"""Lakehouse Lab · Data Engineering Full Course · FL08
Make a slow ShopFlow report fast: read the plan, prune, broadcast, cache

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

# %% A plan reader helper
import re
def plan(df):
    df.collect()                                                    # run it, so the scan metrics are filled in
    ep = df._jdf.queryExecution().executedPlan(); p = ep.toString()
    files = []
    def walk(n):
        if n.metrics().contains("numFiles"): files.append(n.metrics().apply("numFiles").value())
        it = n.children().iterator()
        while it.hasNext(): walk(it.next())
    walk(ep)
    scans = re.findall(r"FileScan (\w+)[^\n]*?ReadSchema: struct<([^>]*)>", p)
    for (fmt, rs), nf in zip(scans, files): print(f"  scan {fmt:8} files read {nf:>3}  columns read: {len(rs.split(','))}")
    print("  joins:", re.findall(r"(BroadcastHashJoin|SortMergeJoin|ShuffledHashJoin)", p) or "none",
          "| shuffles:", p.count("Exchange hashpartitioning"))

# %% Version 1: CSV, broadcast off (the slow default on big data)
spark.conf.set("spark.sql.autoBroadcastJoinThreshold", -1)       # pretend products is too big to broadcast
spark.conf.set("spark.sql.adaptive.enabled", False)              # show the plan as written
rd = lambda n, s: spark.read.option("header", True).option("escape", '"').schema(s).csv(f"{DATA}/{n}.csv")
o = rd("orders", "order_id int, customer_id int, order_ts timestamp, status string, channel string")
i = rd("order_items", "order_id int, line_no int, product_id int, quantity int, discount_pct double")
p = rd("products", "product_id int, product_name string, category string, unit_price double, unit_cost double")
def report(o, i, p):
    return (o.filter((F.col("status") == "completed") & (F.date_format("order_ts", "yyyy-MM") == "2024-11"))
             .join(i, "order_id").join(p.filter("category = 'Electronics'"), "product_id")
             .agg(F.round(F.sum(F.col("quantity") * F.col("unit_price") * (1 - F.col("discount_pct") / 100)), 2).alias("rev")))
v1 = report(o, i, p); print("revenue", v1.first().rev); plan(v1)

# %% Version 2: Parquet, partitioned by month
(o.withColumn("month", F.date_format("order_ts", "yyyy-MM")).write.mode("overwrite").partitionBy("month").parquet("pq/orders"))
i.write.mode("overwrite").parquet("pq/order_items"); p.write.mode("overwrite").parquet("pq/products")
po = spark.read.parquet("pq/orders"); pi = spark.read.parquet("pq/order_items"); pp = spark.read.parquet("pq/products")
v2 = (po.filter((F.col("status") == "completed") & (F.col("month") == "2024-11"))
        .join(pi, "order_id").join(pp.filter("category = 'Electronics'"), "product_id")
        .agg(F.round(F.sum(F.col("quantity") * F.col("unit_price") * (1 - F.col("discount_pct") / 100)), 2).alias("rev")))
n_parts = len([d for d in os.listdir("pq/orders") if d.startswith("month=")])
print("revenue", v2.first().rev, "| month folders on disk", n_parts); plan(v2)
wrong = po.filter(F.date_format("order_ts", "yyyy-MM") == "2024-11").agg(F.count("*"))
print("same filter written on the timestamp instead of the month column:"); plan(wrong)

# %% Version 3: broadcast the small table
v3 = (po.filter((F.col("status") == "completed") & (F.col("month") == "2024-11"))
        .join(pi, "order_id").join(F.broadcast(pp.filter("category = 'Electronics'")), "product_id")
        .agg(F.round(F.sum(F.col("quantity") * F.col("unit_price") * (1 - F.col("discount_pct") / 100)), 2).alias("rev")))
print("revenue", v3.first().rev); plan(v3)
spark.conf.set("spark.sql.autoBroadcastJoinThreshold", 10 * 1024 * 1024); spark.conf.set("spark.sql.adaptive.enabled", True)

# %% Cache only what you reuse
nov = po.filter("month = '2024-11' AND status = 'completed'").join(pi, "order_id").cache()
print("rows cached", nov.count())
by_cat = nov.join(pp, "product_id").groupBy("category").count()
by_ch = nov.groupBy("channel").count()
p1 = by_cat._jdf.queryExecution().executedPlan().toString(); p2 = by_ch._jdf.queryExecution().executedPlan().toString()
print("report 1 uses cache:", "InMemoryTableScan" in p1, "| report 2 uses cache:", "InMemoryTableScan" in p2)
_ = nov.unpersist()
