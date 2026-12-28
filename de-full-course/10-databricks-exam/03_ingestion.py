# Databricks Data Engineer Associate Exam Prep · Section 2: ingestion: Auto Loader, COPY INTO, and incremental streaming with checkpoints (live)
# The code from the video, in the order it is shown.

# ---- Auto Loader
# (shown, not run) Shown, not run: cloudFiles is available on Databricks only.
# (spark.readStream.format("cloudFiles")
#      .option("cloudFiles.format", "json")
#      .option("cloudFiles.schemaLocation", "/Volumes/dev/sales/chk/orders_schema")
#      .option("cloudFiles.schemaEvolutionMode", "addNewColumns")
#      .load("/Volumes/dev/sales/landing/orders/")
#  .writeStream
#      .option("checkpointLocation", "/Volumes/dev/sales/chk/orders")
#      .trigger(availableNow=True)
#      .toTable("dev.sales.bronze_orders"))

# ---- Live: incremental ingestion with a checkpoint
drop_file(1, 1, 100); drop_file(2, 101, 50)
schema = "order_id INT, customer_id STRING, amount DOUBLE, items ARRAY<STRUCT<sku: STRING, qty: INT>>, ts TIMESTAMP"
def ingest():
    q = (spark.readStream.schema(schema).json("landing/orders")
           .withColumn("_ingested_at", F.current_timestamp())
           .writeStream.option("checkpointLocation", "chk/bronze_orders")
           .trigger(availableNow=True).toTable("bronze_orders"))
    q.awaitTermination()
    return q.lastProgress["numInputRows"], spark.table("bronze_orders").count()
print("run 1: new rows, table rows =", ingest())

# ---- Run again, then a new file arrives
print("run 2 (nothing new):", ingest())
drop_file(3, 151, 25)
print("run 3 (one new file):", ingest())

