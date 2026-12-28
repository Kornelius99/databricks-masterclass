# Databricks notebook source
# MAGIC %md
# MAGIC # Build your first Databricks pipeline: CSV → Delta table
# MAGIC **Lakehouse Lab · Free demo class · Databricks + PySpark Bootcamp**
# MAGIC
# MAGIC Today we take a messy ShopFlow orders file and turn it into a clean, trusted Delta table:
# MAGIC
# MAGIC 1. Set up a schema and a volume
# MAGIC 2. Read the raw CSV with PySpark (**bronze**)
# MAGIC 3. Find the data problems
# MAGIC 4. Clean the data (**silver**)
# MAGIC 5. Save it as a Delta table and query it with SQL
# MAGIC 6. Load the next day's file with `MERGE`
# MAGIC 7. Travel back in time
# MAGIC
# MAGIC Runs on **Databricks Free Edition** (serverless). Files: `orders_raw.csv` and `orders_day2.csv` from
# MAGIC github.com/Kornelius99/databricks-masterclass → `live-demo/data`

# COMMAND ----------

# MAGIC %md
# MAGIC ## 1. Set up: a schema for our tables and a volume for our files

# COMMAND ----------

CATALOG = "workspace"          # the default catalog in Databricks Free Edition
SCHEMA = "shopflow_demo"
VOLUME = "raw"

spark.sql(f"CREATE SCHEMA IF NOT EXISTS {CATALOG}.{SCHEMA}")
spark.sql(f"CREATE VOLUME IF NOT EXISTS {CATALOG}.{SCHEMA}.{VOLUME}")
spark.sql(f"USE {CATALOG}.{SCHEMA}")

RAW_PATH = f"/Volumes/{CATALOG}/{SCHEMA}/{VOLUME}"
print("Upload the two CSV files to:", RAW_PATH)

# COMMAND ----------

# MAGIC %md
# MAGIC **Upload the files:** Catalog → workspace → shopflow_demo → raw → **Upload to this volume** →
# MAGIC choose `orders_raw.csv` (keep `orders_day2.csv` for later).

# COMMAND ----------

display(dbutils.fs.ls(RAW_PATH))

# COMMAND ----------

# MAGIC %md
# MAGIC ## 2. Bronze: read the raw file exactly as it arrived
# MAGIC Everything is read as **text** first, so one bad value can never crash the load.

# COMMAND ----------

from pyspark.sql import functions as F

bronze = (
    spark.read
    .option("header", True)
    .csv(f"{RAW_PATH}/orders_raw.csv")              # no inferSchema: everything stays a string
    .withColumn("source_file", F.col("_metadata.file_name"))
    .withColumn("ingested_at", F.current_timestamp())
)

print("rows:", bronze.count())
bronze.printSchema()
display(bronze.limit(10))

# COMMAND ----------

bronze.write.mode("overwrite").saveAsTable("orders_bronze")

# COMMAND ----------

# MAGIC %md
# MAGIC ## 3. Find the problems before we fix them

# COMMAND ----------

checks = bronze.select(
    F.count("*").alias("rows"),
    F.countDistinct("order_id").alias("distinct_orders"),
    F.sum(F.when(F.col("customer_id").isNull(), 1).otherwise(0)).alias("missing_customer"),
    F.sum(F.when(F.expr("try_cast(amount AS DOUBLE)").isNull(), 1).otherwise(0)).alias("amount_not_a_number"),
    F.sum(F.when(F.expr("try_cast(amount AS DOUBLE)") < 0, 1).otherwise(0)).alias("negative_amount"),
    F.sum(F.when(F.expr("try_cast(order_ts AS TIMESTAMP)").isNull(), 1).otherwise(0)).alias("bad_timestamp"),
)
display(checks)

# COMMAND ----------

display(bronze.groupBy("status").count().orderBy("status"))

# COMMAND ----------

# MAGIC %md
# MAGIC ## 4. Silver: clean, type and deduplicate
# MAGIC - fix the status text (spaces, upper case) and label missing channels as `unknown`
# MAGIC - give every column its real type with `try_cast` (bad values become `null`, no crash)
# MAGIC - remove exact duplicates
# MAGIC - send rows that break a rule to **quarantine**, with the reason

# COMMAND ----------

typed = (
    bronze
    .dropDuplicates(["order_id", "customer_id", "order_ts", "status", "channel", "amount"])
    .select(
        F.expr("try_cast(order_id AS INT)").alias("order_id"),
        F.expr("try_cast(customer_id AS INT)").alias("customer_id"),
        F.expr("try_cast(order_ts AS TIMESTAMP)").alias("order_ts"),
        F.lower(F.trim("status")).alias("status"),
        F.coalesce(F.lower(F.trim("channel")), F.lit("unknown")).alias("channel"),
        F.expr("try_cast(amount AS DECIMAL(10,2))").alias("amount"),
        "source_file",
    )
)

reason = (
    F.when(F.col("customer_id").isNull(), "missing customer")
    .when(F.col("amount").isNull(), "amount not a number")
    .when(F.col("amount") < 0, "negative amount")
    .when(F.col("order_ts").isNull(), "bad timestamp")
)
flagged = typed.withColumn("reject_reason", reason)

silver = flagged.filter("reject_reason IS NULL").drop("reject_reason")
quarantine = flagged.filter("reject_reason IS NOT NULL")

print("bronze rows:     ", bronze.count())
print("after dedup:     ", typed.count())
print("silver (clean):  ", silver.count())
print("quarantine (bad):", quarantine.count())

# COMMAND ----------

display(quarantine.groupBy("reject_reason").count())

# COMMAND ----------

# MAGIC %md
# MAGIC ## 5. Save as Delta tables and query with SQL

# COMMAND ----------

silver.write.mode("overwrite").saveAsTable("orders_silver")
quarantine.write.mode("overwrite").saveAsTable("orders_quarantine")

# COMMAND ----------

# MAGIC %sql
# MAGIC SELECT status, COUNT(*) AS orders, ROUND(SUM(amount), 2) AS revenue
# MAGIC FROM orders_silver
# MAGIC GROUP BY status
# MAGIC ORDER BY revenue DESC

# COMMAND ----------

# MAGIC %sql
# MAGIC SELECT channel, DATE_TRUNC('MONTH', order_ts) AS month, ROUND(SUM(amount), 2) AS revenue
# MAGIC FROM orders_silver
# MAGIC WHERE status = 'completed'
# MAGIC GROUP BY ALL
# MAGIC ORDER BY month, channel
# MAGIC LIMIT 12

# COMMAND ----------

# MAGIC %md
# MAGIC ## 6. The next day: load `orders_day2.csv` with MERGE
# MAGIC Upload `orders_day2.csv` to the same volume. It has **status updates** for existing orders and **new orders**.
# MAGIC `MERGE` updates what exists and inserts what's new, and running it twice changes nothing (idempotent).

# COMMAND ----------

day2 = (
    spark.read.option("header", True).csv(f"{RAW_PATH}/orders_day2.csv")
    .select(
        F.expr("try_cast(order_id AS INT)").alias("order_id"),
        F.expr("try_cast(customer_id AS INT)").alias("customer_id"),
        F.expr("try_cast(order_ts AS TIMESTAMP)").alias("order_ts"),
        F.lower(F.trim("status")).alias("status"),
        F.coalesce(F.lower(F.trim("channel")), F.lit("unknown")).alias("channel"),
        F.expr("try_cast(amount AS DECIMAL(10,2))").alias("amount"),
        F.col("_metadata.file_name").alias("source_file"),
    )
)
day2.createOrReplaceTempView("orders_day2")
print("rows in day 2 file:", day2.count())

# COMMAND ----------

# MAGIC %sql
# MAGIC MERGE INTO orders_silver AS t
# MAGIC USING orders_day2 AS s
# MAGIC ON t.order_id = s.order_id
# MAGIC WHEN MATCHED AND t.status <> s.status THEN UPDATE SET t.status = s.status, t.source_file = s.source_file
# MAGIC WHEN NOT MATCHED THEN INSERT *

# COMMAND ----------

# MAGIC %md
# MAGIC ## 7. Time travel: every change is a new version

# COMMAND ----------

# MAGIC %sql
# MAGIC DESCRIBE HISTORY orders_silver

# COMMAND ----------

# MAGIC %sql
# MAGIC SELECT 'version 0' AS version, COUNT(*) AS orders, SUM(CASE WHEN status = 'pending' THEN 1 ELSE 0 END) AS pending
# MAGIC FROM orders_silver VERSION AS OF 0
# MAGIC UNION ALL
# MAGIC SELECT 'latest', COUNT(*), SUM(CASE WHEN status = 'pending' THEN 1 ELSE 0 END)
# MAGIC FROM orders_silver

# COMMAND ----------

# MAGIC %md
# MAGIC ## What we built in one hour
# MAGIC - **Bronze:** the raw file, untouched, with its file name and load time
# MAGIC - **Silver:** typed, deduplicated, validated orders, plus a quarantine table with reasons
# MAGIC - **MERGE:** daily updates and new orders, safe to re-run
# MAGIC - **Time travel:** every version of the table, ready to audit or restore
# MAGIC
# MAGIC In the **4-week Databricks + PySpark Bootcamp** we build the full ShopFlow lakehouse: joins and window functions,
# MAGIC gold tables, incremental ingestion, jobs, performance, and interview preparation.
