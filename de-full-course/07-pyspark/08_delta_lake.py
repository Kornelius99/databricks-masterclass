# PySpark for Data Engineers · Module 8: Writing data and Delta Lake (MERGE, time travel, schema enforcement, OPTIMIZE)
# The code from the video, in the order it is shown.

# ---- Plain files: append is not idempotent
batch = orders.filter(F.col("order_ts") >= "2025-11-01")
print("batch rows:", batch.count())

batch.write.mode("append").parquet("out/pq_orders")
batch.write.mode("append").parquet("out/pq_orders")     # the scheduler retried the job...
print("rows in table after a retry:", spark.read.parquet("out/pq_orders").count())

# ---- Write a Delta table
customers.write.format("delta").mode("overwrite").save("out/delta/customers")

print([f for f in sorted(os.listdir("out/delta/customers/_delta_log")) if f.endswith(".json") and not f.startswith(".")])
spark.read.format("delta").load("out/delta/customers").show(3)

# ---- MERGE: idempotent upserts
from delta.tables import DeltaTable

changes = spark.createDataFrame(
    [(2, "Maya", "Spain", "business"),        # existing customer moved and upgraded
     (501, "Ivy", "Kenya", "consumer")],      # brand-new customer
    "customer_id INT, first_name STRING, country STRING, segment STRING")

target = DeltaTable.forPath(spark, "out/delta/customers")
for attempt in (1, 2):                         # run it twice, like a retry
    (target.alias("t")
           .merge(changes.alias("s"), "t.customer_id = s.customer_id")
           .whenMatchedUpdateAll()
           .whenNotMatchedInsertAll()
           .execute())
    print(f"after merge {attempt}:", target.toDF().count(), "rows")

# ---- History and time travel
(target.history()
       .select("version", "operation",
               F.col("operationMetrics.numTargetRowsUpdated").alias("updated"),
               F.col("operationMetrics.numTargetRowsInserted").alias("inserted"))
       .orderBy("version").show())

v0 = spark.read.format("delta").option("versionAsOf", 0).load("out/delta/customers")
print("Maya in version 0:", v0.filter("customer_id = 2").select("country", "segment").first())
print("Maya now:         ", target.toDF().filter("customer_id = 2").select("country", "segment").first())

# ---- Schema enforcement (and deliberate evolution)
with_vip = changes.withColumn("is_vip", F.lit(True))

try:
    with_vip.write.format("delta").mode("append").save("out/delta/customers")
except Exception as e:
    print("blocked:", err(e))

(with_vip.write.format("delta").mode("append")
         .option("mergeSchema", "true").save("out/delta/customers"))
print(spark.read.format("delta").load("out/delta/customers").columns)

# ---- Overwrite one partition safely: replaceWhere
by_month = orders.withColumn("order_month", F.date_format("order_ts", "yyyy-MM"))
by_month.write.format("delta").mode("overwrite").partitionBy("order_month").save("out/delta/orders")

nov = by_month.filter("order_month = '2025-11'")          # re-run November only
for attempt in (1, 2):
    (nov.write.format("delta").mode("overwrite")
        .option("replaceWhere", "order_month = '2025-11'")
        .save("out/delta/orders"))
print("rows:", spark.read.format("delta").load("out/delta/orders").count())

# ---- Small files: OPTIMIZE (and VACUUM)
for _ in range(5):                                         # five tiny appends
    changes.write.format("delta").mode("append").option("mergeSchema", "true").save("out/delta/customers")
print("files before:", target.detail().first()["numFiles"])

target.optimize().executeCompaction()
print("files after: ", target.detail().first()["numFiles"])

try:
    target.vacuum(0)
except Exception as e:
    print("vacuum(0):", err(e)[:80])

