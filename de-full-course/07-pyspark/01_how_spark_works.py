# PySpark for Data Engineers · Module 1: How Spark works (driver, executors, partitions, lazy evaluation)
# The code from the video, in the order it is shown.

# ---- Start a SparkSession
from pyspark.sql import SparkSession, functions as F

spark = (SparkSession.builder
         .master("local[4]")                  # 4 cores on this machine
         .appName("shopflow")
         .config("spark.sql.session.timeZone", "UTC")
         .getOrCreate())

print(spark.version)
print(spark.sparkContext.master, "| default parallelism:",
      spark.sparkContext.defaultParallelism)

# ---- Partitions: how Spark splits the data
events = spark.read.csv("events_big.csv", header=True,
    schema="event_id INT, customer_id INT, event_ts TIMESTAMP, event_type STRING, amount DOUBLE")

print("partitions:", events.rdd.getNumPartitions())
print("max bytes per partition:", spark.conf.get("spark.sql.files.maxPartitionBytes"))

(events.withColumn("partition", F.spark_partition_id())
       .groupBy("partition").count().orderBy("partition").show())

# ---- Lazy evaluation: transformations build a plan
t0 = time.perf_counter()
top_spenders = (events
    .filter(F.col("event_type") == "purchase")
    .groupBy("customer_id")
    .agg(F.sum("amount").alias("spend"))
    .orderBy(F.desc("spend")))
print(f"transformations: {time.perf_counter() - t0:.2f}s  (nothing ran yet)")

t0 = time.perf_counter()
top_spenders.show(3)
print(f"action show():   {time.perf_counter() - t0:.2f}s")

# ---- Read the plan with explain()
plan(top_spenders)

# ---- A narrow-only plan: no Exchange
purchases = events.filter(F.col("event_type") == "purchase").select("customer_id", "amount")
plan(purchases)
print("\nshuffle partitions:", spark.conf.get("spark.sql.shuffle.partitions"),
      "| adaptive execution:", spark.conf.get("spark.sql.adaptive.enabled"))

