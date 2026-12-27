"""Lakehouse Lab · Data Engineering Full Course · FL12
Final project: the ShopFlow medallion pipeline, end to end, with quality gates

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

# %% Today's raw drop, with three bad lines planted
os.makedirs("landing", exist_ok=True)
shutil.copy(f"{DATA}/order_items.csv", "landing/order_items.csv")
with open("landing/order_items.csv", "a") as f:
    f.write("2,1,9,1,0.10\n")           # an exact duplicate of order 2, line 1 (a re-sent line)
    f.write("10,9,3,-2,0.00\n")         # negative quantity
    f.write("11,9,99,1,0.00\n")         # product 99 doesn't exist
for n in ["orders", "products", "customers"]: shutil.copy(f"{DATA}/{n}.csv", f"landing/{n}.csv")
print(open("landing/order_items.csv").read().splitlines()[-3:])

# %% Bronze: everything as it arrived, plus load metadata
RUN = "2025-12-01"
def bronze(name):
    df = (spark.read.option("header", True).option("escape", '"').csv(f"landing/{name}.csv")       # all strings: keep it raw
          .withColumn("_file", F.input_file_name()).withColumn("_run", F.lit(RUN)))
    df.write.format("delta").mode("overwrite").option("replaceWhere", f"_run = '{RUN}'").partitionBy("_run").save(f"lake/bronze/{name}")
    return spark.read.format("delta").load(f"lake/bronze/{name}").filter(f"_run = '{RUN}'")
b = {n: bronze(n) for n in ["orders", "order_items", "products", "customers"]}
for n, df in b.items(): print(f"bronze {n:12} {df.count():>6} rows")

# %% Silver: types, rules, quarantine, dedupe
items = b["order_items"].select(F.col("order_id").cast("int").alias("order_id"), F.col("line_no").cast("int").alias("line_no"),
          F.col("product_id").cast("int").alias("product_id"), F.col("quantity").cast("int").alias("quantity"),
          F.col("discount_pct").cast("double").alias("discount_pct"))
products = b["products"].select(F.col("product_id").cast("int").alias("product_id"), "product_name", "category",
          F.col("unit_price").cast("double").alias("unit_price"))
known = products.select("product_id").withColumn("_known", F.lit(True))
checked = (items.join(known, "product_id", "left")
    .withColumn("_reason", F.when(F.col("quantity") <= 0, "quantity <= 0")
                            .when(F.col("_known").isNull(), "unknown product")))
quarantine = checked.filter("_reason IS NOT NULL")
from pyspark.sql import Window
key = ["order_id", "line_no"]
good = checked.filter("_reason IS NULL")
conflicts = good.groupBy(key).agg(F.countDistinct("product_id", "quantity", "discount_pct").alias("versions")).filter("versions > 1")
good = good.withColumn("_rn", F.row_number().over(Window.partitionBy(key).orderBy("product_id")))
dupes = good.filter("_rn > 1")
silver_items = good.filter("_rn = 1").drop("_known", "_reason", "_rn")
silver_items.write.format("delta").mode("overwrite").save("lake/silver/order_items")
quarantine.drop("_known").write.format("delta").mode("overwrite").save("lake/quarantine/order_items")
print(f"bronze {items.count()} = silver {silver_items.count()} + quarantine {quarantine.count()} + duplicates {dupes.count()}"
      f" | same key, different values: {conflicts.count()}")
quarantine.select("order_id", "line_no", "product_id", "quantity", "_reason").show()
dupes.select("order_id", "line_no", "product_id", "quantity").show()

# %% Gold: daily revenue by category
orders = b["orders"].select(F.col("order_id").cast("int").alias("order_id"), F.to_timestamp("order_ts").alias("order_ts"), "status")
gold = (spark.read.format("delta").load("lake/silver/order_items")
        .join(orders.filter("status = 'completed'"), "order_id").join(products, "product_id")
        .groupBy(F.to_date("order_ts").alias("day"), "category")
        .agg(F.countDistinct("order_id").alias("orders"),
             F.round(F.sum((F.col("quantity") * F.col("unit_price") * (1 - F.col("discount_pct") / 100)).cast("decimal(18,4)")), 2).alias("revenue")))
gold.orderBy(F.desc("day"), "category").show(5)

# %% Quality gates before publishing
total = float(gold.agg(F.sum("revenue")).first()[0])                               # decimal: exact, same every run
gates = {
    "no negative revenue":            gold.filter("revenue < 0").count() == 0,
    "no key conflicts in silver":     conflicts.count() == 0,
    "quarantine under 0.1% of lines": quarantine.count() / items.count() < 0.001,
    "revenue within 1% of yesterday": abs(total - 1869420.62) / 1869420.62 < 0.01,     # yesterday's published total
    "every category present":         gold.select("category").distinct().count() == products.select("category").distinct().count(),
}
for g, ok in gates.items(): print(f"  {'PASS' if ok else 'FAIL'}  {g}")
if all(gates.values()):
    gold.write.format("delta").mode("overwrite").save("lake/gold/daily_category_revenue"); print("published", round(total, 2))
else: print("NOT published: yesterday's gold stays live")

# %% Re-run bronze for the same day: replaced, not doubled
v_before = DeltaTable.forPath(spark, "lake/gold/daily_category_revenue").history(1).first().version
b = {n: bronze(n) for n in ["orders", "order_items", "products", "customers"]}
again = spark.read.format("delta").load("lake/bronze/order_items").count()
g = spark.read.format("delta").load("lake/gold/daily_category_revenue")
print(f"bronze order_items after re-run: {again} rows (not doubled) | published gold total {float(g.agg(F.sum('revenue')).first()[0])}")
