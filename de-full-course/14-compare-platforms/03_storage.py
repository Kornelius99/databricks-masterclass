# Databricks vs Snowflake vs Fabric · Where your data lives: open Delta files vs managed storage, shown live
# The code from the video, in the order it is shown.

# ---- Write a Delta table with Spark (what Databricks and Fabric do)
raw = spark.read.option("header", True).option("inferSchema", True).csv("data/landing")
daily = raw.groupBy("order_date").agg(F.count("*").alias("orders"))
daily.write.format("delta").mode("overwrite").save("data/daily_orders")
print(sorted(x for x in os.listdir("data/daily_orders") if not x.startswith(".")))

# ---- Read the same files with a different engine
from deltalake import DeltaTable          # no Spark: the delta-rs library
t = DeltaTable("data/daily_orders")
print("version:", t.version(), "| log:", delta_log("data/daily_orders"))
print(t.to_pandas(engine="datafusion").sort_values("order_date").head(4).to_string(index=False))

