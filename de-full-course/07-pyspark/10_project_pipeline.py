# PySpark for Data Engineers · Module 10: Project, a bronze/silver/gold lakehouse pipeline with data quality checks
# The code from the video, in the order it is shown.

# ---- Bronze: land raw data with metadata
LAKE = "out/lake"
RAW_SCHEMA = "event_id STRING, customer_id STRING, event_ts STRING, event_type STRING, amount STRING"

def load_bronze(path, batch_id):
    raw = (spark.read.csv(path, header=True, schema=RAW_SCHEMA)
           .withColumn("_source_file", F.col("_metadata.file_name"))
           .withColumn("_batch_id", F.lit(batch_id))
           .withColumn("_ingested_at", F.current_timestamp()))
    (raw.write.format("delta").mode("overwrite")
        .option("replaceWhere", f"_batch_id = '{batch_id}'")
        .partitionBy("_batch_id").save(f"{LAKE}/bronze_events"))
    return spark.read.format("delta").load(f"{LAKE}/bronze_events").filter(F.col("_batch_id") == batch_id).count()

t0 = time.perf_counter()
print("bronze rows:", load_bronze("events_big.csv", "2024-full"), f"({time.perf_counter() - t0:.1f}s)")

# ---- Silver: type, validate, deduplicate
from pyspark.sql import Window

def build_silver_batch(batch_id):
    b = spark.read.format("delta").load(f"{LAKE}/bronze_events").filter(F.col("_batch_id") == batch_id)
    typed = b.select(
        F.expr("try_cast(event_id AS BIGINT)").alias("event_id"),
        F.expr("try_cast(customer_id AS INT)").alias("customer_id"),
        F.try_to_timestamp("event_ts").alias("event_ts"),
        F.lower(F.trim("event_type")).alias("event_type"),
        F.expr("try_cast(amount AS DECIMAL(12,2))").alias("amount"),
        "_ingested_at")
    valid = (F.col("event_id").isNotNull() & F.col("event_ts").isNotNull()
             & F.col("event_type").isin("page_view", "add_to_cart", "purchase"))
    w = Window.partitionBy("event_id").orderBy(F.desc("_ingested_at"))
    good = (typed.filter(valid)
                 .withColumn("rn", F.row_number().over(w)).filter("rn = 1").drop("rn")
                 .withColumn("event_date", F.to_date("event_ts")))
    rejects = typed.filter(~valid)
    return good, rejects

silver_batch, rejects = build_silver_batch("2024-full")
print("valid:", silver_batch.count(), "| rejected:", rejects.count())

# ---- Silver: MERGE so re-runs never duplicate
from delta.tables import DeltaTable

def merge_silver(batch):
    path = f"{LAKE}/silver_events"
    if not DeltaTable.isDeltaTable(spark, path):
        batch.limit(0).write.format("delta").partitionBy("event_date").save(path)
    (DeltaTable.forPath(spark, path).alias("t")
        .merge(batch.alias("s"), "t.event_id = s.event_id AND t.event_date = s.event_date")
        .whenMatchedUpdateAll()
        .whenNotMatchedInsertAll()
        .execute())
    return spark.read.format("delta").load(path).count()

t0 = time.perf_counter()
print("silver rows:", merge_silver(silver_batch), f"({time.perf_counter() - t0:.1f}s)")

# ---- Gold: daily KPIs and funnel conversion
def build_gold():
    s = spark.read.format("delta").load(f"{LAKE}/silver_events")
    daily = (s.groupBy("event_date")
              .agg(F.countDistinct("customer_id").alias("active_users"),
                   F.countDistinct(F.when(F.col("event_type") == "add_to_cart", F.col("customer_id"))).alias("carters"),
                   F.countDistinct(F.when(F.col("event_type") == "purchase", F.col("customer_id"))).alias("buyers"),
                   F.sum(F.when(F.col("event_type") == "purchase", F.col("amount"))).alias("revenue"))
              .withColumn("conversion_pct", F.round(100 * F.col("buyers") / F.col("active_users"), 2)))
    daily.write.format("delta").mode("overwrite").save(f"{LAKE}/gold_daily_kpis")
    return spark.read.format("delta").load(f"{LAKE}/gold_daily_kpis")

gold = build_gold()
gold.orderBy("event_date").show(5)

# ---- Data quality gate
class DataQualityError(Exception): pass

def quality_gate(batch_id):
    bronze = spark.read.format("delta").load(f"{LAKE}/bronze_events").filter(F.col("_batch_id") == batch_id)
    silver = spark.read.format("delta").load(f"{LAKE}/silver_events")
    gold = spark.read.format("delta").load(f"{LAKE}/gold_daily_kpis")
    s = silver.agg(F.count("*").alias("rows"), F.countDistinct("event_id").alias("ids"),
                   F.sum(F.col("event_id").isNull().cast("int")).alias("null_ids")).first()
    checks = {
        "silver ids unique": s["rows"] == s["ids"],
        "no null keys": s["null_ids"] == 0,
        "bronze ids all in silver": bronze.select("event_id").distinct().count() == s["ids"],
        "gold revenue = silver revenue": gold.agg(F.sum("revenue")).first()[0]
            == silver.filter("event_type = 'purchase'").agg(F.sum("amount")).first()[0],
        "conversion between 0 and 100": gold.filter("conversion_pct < 0 OR conversion_pct > 100").count() == 0,
    }
    for name, ok in checks.items(): print(f"  {'PASS' if ok else 'FAIL'}  {name}")
    if not all(checks.values()): raise DataQualityError([n for n, ok in checks.items() if not ok])

quality_gate("2024-full")

# ---- Re-run everything: still correct
def run_pipeline(path, batch_id):
    load_bronze(path, batch_id)
    batch, _ = build_silver_batch(batch_id)
    merge_silver(batch)
    build_gold()
    quality_gate(batch_id)

t0 = time.perf_counter()
run_pipeline("events_big.csv", "2024-full")                  # the scheduler retries...
print(f"re-run finished in {time.perf_counter() - t0:.0f}s")
for layer in ["bronze_events", "silver_events", "gold_daily_kpis"]:
    print(f"{layer:16} {spark.read.format('delta').load(f'{LAKE}/{layer}').count():>9,} rows")

