# Databricks vs Snowflake vs Fabric · The same pipeline in all three: PySpark run live, Snowflake and Fabric versions shown
# The code from the video, in the order it is shown.

# ---- Databricks style: PySpark (run live)
raw = spark.read.option("header", True).option("inferSchema", True).csv("data/landing")
clean = raw.dropDuplicates(["order_id"]).filter(F.col("amount") > 0)
daily = (clean.groupBy("order_date")
         .agg(F.count("*").alias("orders"), F.round(F.sum("amount"), 2).alias("revenue"))
         .orderBy("order_date"))
daily.write.format("delta").mode("overwrite").save("data/daily_revenue")
print("raw:", raw.count(), "| clean:", clean.count(), "| days:", daily.count())
daily.show(4)

# ---- Fabric style: notebook + pipeline (shown, not run)
# (shown, not run) Shown, not run: this needs a Fabric capacity.
# # Fabric notebook attached to a Lakehouse (Spark, same API as above)
# raw = spark.read.option("header", True).csv("Files/landing/orders")
# clean = raw.dropDuplicates(["order_id"]).filter("amount > 0")
# (clean.groupBy("order_date").agg(F.count("*").alias("orders"), F.sum("amount").alias("revenue"))
#       .write.mode("overwrite").saveAsTable("daily_revenue"))      # Delta table in OneLake
# # Data Factory pipeline: Copy activity -> this notebook -> refresh Power BI (Direct Lake)

