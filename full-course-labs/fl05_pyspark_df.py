"""Lakehouse Lab · Data Engineering Full Course · FL05
PySpark DataFrames on ShopFlow: read, schema, clean, aggregate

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

# %% Inferred schema vs explicit schema
inferred = spark.read.option("header", True).option("inferSchema", True).csv(f"{DATA}/orders.csv")
no_infer = spark.read.option("header", True).csv(f"{DATA}/orders.csv")
explicit = (spark.read.option("header", True)
            .schema("order_id int, customer_id int, order_ts timestamp, status string, channel string")
            .csv(f"{DATA}/orders.csv"))
for name, df in [("no inference", no_infer), ("inferSchema", inferred), ("explicit", explicit)]:
    print(f"{name:13}", ", ".join(f"{f.name}:{f.dataType.simpleString()}" for f in df.schema.fields))

# %% select, filter, withColumn
orders = explicit
o = (orders
     .withColumn("order_date", F.to_date("order_ts"))
     .withColumn("channel", F.coalesce("channel", F.lit("unknown")))          # null -> 'unknown', on purpose
     .withColumn("is_weekend", F.dayofweek("order_ts").isin(1, 7))
     .filter(F.col("customer_id").isNotNull()))
o.select("order_id", "order_date", "channel", "status", "is_weekend").show(5)
print("rows", o.count(), "| unknown channel", o.filter("channel = 'unknown'").count())

# %% Join the line items and products, then aggregate
items = spark.read.option("header", True).schema("order_id int, line_no int, product_id int, quantity int, discount_pct double").csv(f"{DATA}/order_items.csv")
products = spark.read.option("header", True).option("escape", '"').schema("product_id int, product_name string, category string, unit_price double, unit_cost double").csv(f"{DATA}/products.csv")
lines = (o.filter("status = 'completed'").join(items, "order_id").join(products, "product_id")
         .withColumn("revenue", F.col("quantity") * F.col("unit_price") * (1 - F.col("discount_pct") / 100))
         .withColumn("margin", F.col("revenue") - F.col("quantity") * F.col("unit_cost")))
(lines.groupBy("category")
      .agg(F.countDistinct("order_id").alias("orders"), F.round(F.sum("revenue"), 2).alias("revenue"),
           F.round(100 * F.sum("margin") / F.sum("revenue"), 1).alias("margin_pct"))
      .orderBy(F.desc("revenue")).show())

# %% Check against the SQL lab's total
total_df = lines.agg(F.sum("revenue")).first()[0]
all_completed = (orders.filter("status = 'completed'").join(items, "order_id").join(products, "product_id")
                 .agg(F.sum(F.col("quantity") * F.col("unit_price") * (1 - F.col("discount_pct") / 100))).first()[0])
print(f"this lab {total_df:,.2f} | all completed orders {all_completed:,.2f} | difference {all_completed - total_df:,.2f}")
print("completed orders with no customer:", orders.filter("status = 'completed' AND customer_id IS NULL").count())
