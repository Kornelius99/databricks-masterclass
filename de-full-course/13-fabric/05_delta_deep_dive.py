# Microsoft Fabric · Module 5: Delta Lake in Fabric: SCD Type 2, schema evolution, OPTIMIZE, VACUUM and RESTORE
# The code from the video, in the order it is shown.

# ---- Initial load of dim_customer
def stage(path):
    return (spark.read.option("header", True).csv(path)
            .withColumn("row_hash", F.sha2(F.concat_ws("|", "name", "city", "email"), 256))
            .withColumn("valid_from", F.to_date("updated_at")).drop("updated_at"))

(stage("Files/landing/customers/customers.csv")
    .withColumn("valid_to", F.lit(None).cast("date"))
    .withColumn("is_current", F.lit(True))
    .write.format("delta").saveAsTable("dim_customer"))

spark.table("dim_customer").select("customer_id", "city", "email", "valid_from", "is_current").show()

# ---- SCD Type 2 in one MERGE
src = stage("Files/landing/customers/customers_2026-12-05.csv")
cur = spark.table("dim_customer").where("is_current").select("customer_id", F.col("row_hash").alias("old"))
changed = src.join(cur, "customer_id").where("row_hash <> old").drop("old")

staged = (src.withColumn("merge_key", F.col("customer_id"))                 # closes the old row
             .unionByName(changed.withColumn("merge_key", F.lit(None).cast("string"))))  # inserts the new one

cols = ["customer_id", "name", "city", "email", "row_hash", "valid_from"]
(DeltaTable.forName(spark, "dim_customer").alias("t")
    .merge(staged.alias("s"), "t.customer_id = s.merge_key AND t.is_current")
    .whenMatchedUpdate(condition="t.row_hash <> s.row_hash",
                       set={"is_current": "false", "valid_to": "s.valid_from"})
    .whenNotMatchedInsert(values={**{c: f"s.{c}" for c in cols},
                                  "valid_to": "null", "is_current": "true"})
    .execute().show())

# ---- Schema evolution: a new column arrives
extra = spark.createDataFrame([("O2001", "C1", "P1", 1, "mobile_app")],
                              "order_id STRING, customer_id STRING, product_id STRING, quantity INT, channel STRING")
extra.limit(0).drop("channel").write.format("delta").saveAsTable("orders")   # existing table, 4 columns

try:
    extra.write.format("delta").mode("append").saveAsTable("orders")
except Exception as e:
    print("without mergeSchema:", type(e).__name__)

extra.write.format("delta").mode("append").option("mergeSchema", "true").saveAsTable("orders")
print("with mergeSchema   :", spark.table("orders").columns)

# ---- The small files problem
for i in range(20):                                 # 20 tiny micro-batches
    spark.range(i * 50, (i + 1) * 50).withColumn("clicks", F.col("id") % 7) \
         .coalesce(1).write.format("delta").mode("append").saveAsTable("events")

detail = lambda: spark.sql("DESCRIBE DETAIL events").select("numFiles", "sizeInBytes").first()
print("before OPTIMIZE:", detail())

m = spark.sql("OPTIMIZE events").select("metrics.numFilesRemoved", "metrics.numFilesAdded").first()
print("OPTIMIZE removed", m[0], "files, added", m[1])
print("after OPTIMIZE :", detail())

# ---- VACUUM: the old files are still there
on_disk = lambda: len(glob.glob("Tables/events/*.parquet"))
print("parquet files on disk before VACUUM:", on_disk())

spark.sql("VACUUM events RETAIN 0 HOURS")          # demo only! default keeps 7 days
print("parquet files on disk after VACUUM :", on_disk())

# ---- The oops moment: RESTORE
spark.sql("DELETE FROM dim_customer WHERE city = 'Leeds'")     # someone forgot the AND ...
print("rows after the bad delete:", spark.table("dim_customer").count())

bad = spark.sql("DESCRIBE HISTORY dim_customer").first()["version"]
spark.sql(f"RESTORE TABLE dim_customer TO VERSION AS OF {bad - 1}")
print("rows after RESTORE       :", spark.table("dim_customer").count())

