# Microsoft Fabric · Module 4: Spark notebooks in Fabric: bronze to silver with PySpark, quarantine and MERGE
# The code from the video, in the order it is shown.

# ---- Step 1: type and clean
b = spark.table("lh_bronze.orders_raw")

typed = b.select(
    F.trim("order_id").alias("order_id"),
    F.upper(F.trim("customer_id")).alias("customer_id"),
    F.upper(F.trim("product_id")).alias("product_id"),
    F.expr("try_cast(quantity AS INT)").alias("quantity"),
    F.to_timestamp("order_ts").alias("order_ts"),
    "_source_file", "_ingested_at")

typed.printSchema()

# ---- Step 2: remove duplicates, keep the latest
w = Window.partitionBy("order_id").orderBy(F.col("_ingested_at").desc(),
                                           F.col("_source_file").desc())
deduped = (typed.withColumn("rn", F.row_number().over(w))
                .where("rn = 1").drop("rn"))

print("typed rows  :", typed.count())
print("unique rows :", deduped.count())

# ---- Step 3: quarantine bad rows, with a reason
known = spark.table("lh_bronze.customers_raw").select("customer_id", F.lit(True).alias("known"))

checked = (deduped.join(known, "customer_id", "left")
    .withColumn("reason", F.when(F.col("quantity").isNull(), "quantity is not a number")
                           .when(F.col("quantity") <= 0, "quantity must be positive")
                           .when(F.col("known").isNull(), "unknown customer"))
    .drop("known"))

good = checked.where("reason IS NULL").drop("reason")
bad  = checked.where("reason IS NOT NULL")
bad.write.format("delta").mode("append").saveAsTable("lh_silver.orders_quarantine")
bad.select("order_id", "customer_id", "quantity", "reason", "_source_file").show(truncate=False)

# ---- Step 4: prove every row is accounted for
n_bronze, n_good, n_bad = b.count(), good.count(), bad.count()
n_dupes = n_bronze - deduped.count()

print(f"bronze {n_bronze} = silver {n_good} + quarantine {n_bad} + duplicates {n_dupes}")
assert n_bronze == n_good + n_bad + n_dupes, "rows lost between bronze and silver!"

# ---- Step 5: MERGE into silver, safe to re-run
spark.sql("""CREATE TABLE IF NOT EXISTS lh_silver.orders (order_id STRING, customer_id STRING,
             product_id STRING, quantity INT, order_ts TIMESTAMP, _source_file STRING,
             _ingested_at TIMESTAMP) USING DELTA""")

def upsert(df):
    t = DeltaTable.forName(spark, "lh_silver.orders")
    (t.alias("t").merge(df.alias("s"), "t.order_id = s.order_id")
      .whenMatchedUpdateAll(condition="s._ingested_at > t._ingested_at")
      .whenNotMatchedInsertAll().execute())
    m = t.history(1).first()["operationMetrics"]
    print("inserted:", m["numTargetRowsInserted"], " updated:", m["numTargetRowsUpdated"])

upsert(good)      # first run
upsert(good)      # the pipeline retries: run it again

