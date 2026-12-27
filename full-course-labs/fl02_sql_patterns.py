"""Lakehouse Lab · Data Engineering Full Course · FL02
SQL interview patterns on ShopFlow: dedupe, running totals, gaps, top-N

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

# %% Setup: load ShopFlow and plant duplicates
from shop import load
t = load(spark)
# a re-run of yesterday's load appended 40 orders a second time, with a later load time
dup = t["orders"].orderBy("order_id").limit(40)
raw = (t["orders"].withColumn("loaded_at", F.lit("2025-01-01 02:00").cast("timestamp"))
       .unionByName(dup.withColumn("loaded_at", F.lit("2025-01-02 02:00").cast("timestamp"))))
raw.createOrReplaceTempView("orders_raw")
print("orders_raw rows:", raw.count(), "| distinct order_id:", raw.select("order_id").distinct().count())

# %% Pattern 1: deduplicate, keep the latest load
spark.sql("""
WITH ranked AS (
  SELECT *, row_number() OVER (PARTITION BY order_id ORDER BY loaded_at DESC) AS rn
  FROM orders_raw)
SELECT count(*) AS rows_after, count(DISTINCT order_id) AS distinct_ids,
       sum(CASE WHEN loaded_at = '2025-01-02 02:00' THEN 1 ELSE 0 END) AS from_rerun
FROM ranked WHERE rn = 1
""").show(30)

# %% Pattern 2: running total of revenue
spark.sql("""
WITH daily AS (
  SELECT to_date(o.order_ts) AS day,
         round(sum(i.quantity * p.unit_price * (1 - i.discount_pct / 100)), 2) AS revenue
  FROM orders o JOIN order_items i USING (order_id) JOIN products p USING (product_id)
  WHERE o.status = 'completed' AND o.order_ts >= '2024-12-01' AND o.order_ts < '2025-01-01'
  GROUP BY 1)
SELECT day, revenue,
       round(sum(revenue) OVER (ORDER BY day ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW), 2) AS month_to_date,
       round(avg(revenue) OVER (ORDER BY day ROWS BETWEEN 6 PRECEDING AND CURRENT ROW), 2) AS avg_7d
FROM daily ORDER BY day LIMIT 10
""").show(30)

# %% Pattern 3: gaps, days between a customer's orders
spark.sql("""
WITH o AS (
  SELECT customer_id, order_ts,
         datediff(order_ts, lag(order_ts) OVER (PARTITION BY customer_id ORDER BY order_ts)) AS gap_days
  FROM orders WHERE customer_id IS NOT NULL)
SELECT count(DISTINCT customer_id) AS customers,
       round(percentile_approx(gap_days, 0.5), 0) AS median_gap,
       sum(CASE WHEN gap_days > 90 THEN 1 ELSE 0 END) AS gaps_over_90d,
       sum(CASE WHEN gap_days IS NULL THEN 1 ELSE 0 END) AS first_orders
FROM o
""").show(30)

# %% Pattern 4: top 2 products per category
spark.sql("""
WITH s AS (
  SELECT p.category, p.product_name, sum(i.quantity) AS units
  FROM order_items i JOIN orders o USING (order_id) JOIN products p USING (product_id)
  WHERE o.status = 'completed' GROUP BY 1, 2),
r AS (SELECT *, dense_rank() OVER (PARTITION BY category ORDER BY units DESC) AS rk FROM s)
SELECT category, rk, product_name, units FROM r WHERE rk <= 2 ORDER BY category, rk
""").show(30)
