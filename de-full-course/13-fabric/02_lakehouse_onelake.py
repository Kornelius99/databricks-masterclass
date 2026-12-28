# Microsoft Fabric · Module 2: The Fabric lakehouse, Files vs Tables, Delta, shortcuts and the SQL endpoint
# The code from the video, in the order it is shown.

# ---- The landing zone: what's in Files?
for root, dirs, files in sorted(os.walk("Files")):
    for f in sorted(files):
        path = os.path.join(root, f)
        print(f"{path:<52} {os.path.getsize(path):>5} bytes")

# ---- Read the raw orders with Spark
raw = (spark.read
            .option("header", True)
            .schema("order_id STRING, customer_id STRING, product_id STRING, quantity STRING, order_ts STRING")
            .csv("Files/landing/orders/"))
raw.show()

# ---- Write bronze as a Delta table
bronze = (raw.withColumn("_source_file", F.col("_metadata.file_name"))
             .withColumn("_ingested_at", F.current_timestamp()))

bronze.write.format("delta").mode("append").saveAsTable("orders_raw")

for f in sorted(os.listdir("Tables/orders_raw")):
    if not f.startswith("."): print(f)

# ---- Inside the _delta_log
log = "Tables/orders_raw/_delta_log/00000000000000000000.json"
for line in open(log):
    action = json.loads(line)
    kind = list(action)[0]
    detail = action[kind].get("path", action[kind].get("operation", ""))
    print(f"{kind:<12} {str(detail)[:70]}")

# ---- A new day arrives: append and version
md.add_day(".", "2026-12-03")            # the pipeline lands tomorrow's file

new = (spark.read.option("header", True).schema(raw.schema)
            .csv("Files/landing/orders/orders_2026-12-03.csv")
            .withColumn("_source_file", F.col("_metadata.file_name"))
            .withColumn("_ingested_at", F.current_timestamp()))
new.write.format("delta").mode("append").saveAsTable("orders_raw")

spark.sql("DESCRIBE HISTORY orders_raw") \
     .select("version", "operation", "operationMetrics.numOutputRows").show(truncate=False)

# ---- Time travel: what did the table look like yesterday?
v0 = spark.read.option("versionAsOf", 0).table("orders_raw").count()
now = spark.table("orders_raw").count()
print("version 0:", v0, "rows")
print("current  :", now, "rows")

