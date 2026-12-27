"""Lakehouse Lab · Data Engineering Full Course · FL15
Build the ShopFlow star schema: dim_date, dim_customer, dim_product, dim_channel, fct_sales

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

# %% Dimensions: product, customer, channel (with 'unknown')
from shop import load
t = load(spark)
from pyspark.sql import Window
dim_product = t["products"].select(F.row_number().over(Window.orderBy("product_id")).alias("product_key"),
                                   "product_id", "product_name", "category", "unit_price")
dim_customer = t["customers"].select(F.row_number().over(Window.orderBy("customer_id")).alias("customer_key"),
                                     "customer_id", "country", "segment")
ch = t["orders"].select("channel").distinct().filter("channel IS NOT NULL")
dim_channel = (ch.select(F.row_number().over(Window.orderBy("channel")).alias("channel_key"), "channel")
               .unionByName(spark.createDataFrame([(-1, "unknown")], "channel_key int, channel string")))
for n, d in [("dim_product", dim_product), ("dim_customer", dim_customer), ("dim_channel", dim_channel)]: print(f"{n:13} {d.count():>4} rows")
dim_channel.orderBy("channel_key").show()

# %% dim_date: generated, one row per day
dim_date = (spark.sql("SELECT explode(sequence(to_date('2024-01-01'), to_date('2025-12-31'), interval 1 day)) AS date")
    .select(F.date_format("date", "yyyyMMdd").cast("int").alias("date_key"), "date", F.year("date").alias("year"),
            F.quarter("date").alias("quarter"), F.date_format("date", "MMM").alias("month_name"),
            F.date_format("date", "E").alias("weekday"), F.dayofweek("date").isin(1, 7).alias("is_weekend")))
print("dim_date rows", dim_date.count()); dim_date.filter("date BETWEEN '2024-11-29' AND '2024-12-02'").show()

# %% fct_sales at the declared grain: one row per order line
o, i = t["orders"].filter("status = 'completed'"), t["order_items"]
fct = (i.join(o, "order_id")
       .join(dim_product.select("product_id", "product_key", "unit_price"), "product_id")
       .join(dim_customer.select("customer_id", "customer_key"), "customer_id", "left")
       .join(dim_channel, o.channel.eqNullSafe(dim_channel.channel), "left")
       .select("order_id", "line_no", F.date_format("order_ts", "yyyyMMdd").cast("int").alias("date_key"),
               F.coalesce("customer_key", F.lit(-1)).alias("customer_key"), "product_key",
               F.coalesce("channel_key", F.lit(-1)).alias("channel_key"), "quantity",
               (F.col("quantity") * F.col("unit_price") * (1 - F.col("discount_pct") / 100)).cast("decimal(18,4)").alias("net_amount")))
fct.show(3)

# %% Three checks: grain, keys, money
dup = fct.groupBy("order_id", "line_no").count().filter("count > 1").count()
orphan_dates = fct.join(dim_date, "date_key", "left_anti").count()
unknown = fct.filter("channel_key = -1").count()
total = float(fct.agg(F.sum("net_amount")).first()[0])
print(f"grain duplicates: {dup} | date keys missing from dim_date: {orphan_dates} | lines with unknown channel: {unknown}")
print(f"fact total {total:,.2f}  (lab 1 total: 1,869,420.62)")

# %% The star query analysts will write
for n, d in [("fct_sales", fct), ("dim_date", dim_date), ("dim_product", dim_product), ("dim_channel", dim_channel)]: d.createOrReplaceTempView(n)
spark.sql("""
  SELECT d.year, d.quarter, p.category, c.channel, round(sum(f.net_amount), 0) AS revenue
  FROM fct_sales f
  JOIN dim_date d    ON d.date_key = f.date_key
  JOIN dim_product p ON p.product_key = f.product_key
  JOIN dim_channel c ON c.channel_key = f.channel_key
  WHERE d.year = 2025 AND d.quarter = 3 AND p.category = 'Home'
  GROUP BY 1, 2, 3, 4 ORDER BY revenue DESC""").show()
