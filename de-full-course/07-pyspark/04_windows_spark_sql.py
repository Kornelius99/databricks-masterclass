# PySpark for Data Engineers · Module 4: Window functions and Spark SQL
# The code from the video, in the order it is shown.

# ---- Defining a window
# (shown, not run) Shown in the video, not run.
# from pyspark.sql import Window
# 
# w = (Window
#      .partitionBy("customer_id")           # PARTITION BY
#      .orderBy(F.desc("order_ts")))          # ORDER BY
# 
# running = (Window.partitionBy("country").orderBy("month")
#            .rowsBetween(Window.unboundedPreceding, Window.currentRow))   # frame
# 
# df.withColumn("rn", F.row_number().over(w))

# ---- Latest record per key with row_number
from pyspark.sql import Window

w = Window.partitionBy("customer_id").orderBy(F.desc("order_ts"), F.desc("order_id"))
latest = (facts.withColumn("rn", F.row_number().over(w))
               .filter(F.col("rn") == 1)
               .drop("rn"))

print(facts.count(), "orders ->", latest.count(), "customers")
latest.select("customer_id", "order_id", "order_ts", "order_value").orderBy("customer_id").show(3)

# ---- Top N per group with dense_rank
prod = (lines.join(orders.filter(F.col("status") == "completed").select("order_id"), "order_id")
             .groupBy("category", "product_name")
             .agg(F.round(F.sum("revenue"), 0).alias("revenue")))

w = Window.partitionBy("category").orderBy(F.desc("revenue"))
(prod.withColumn("rank", F.dense_rank().over(w))
     .filter(F.col("rank") <= 2)
     .orderBy("category", "rank")
     .show(truncate=False))

# ---- lag: month over month per country
monthly = (facts.groupBy("country", F.date_format("order_ts", "yyyy-MM").alias("month"))
                .agg(F.round(F.sum("order_value"), 0).alias("revenue")))

w = Window.partitionBy("country").orderBy("month")
(monthly.withColumn("prev", F.lag("revenue").over(w))
        .withColumn("mom_pct", F.round(100 * (F.col("revenue") / F.col("prev") - 1), 1))
        .filter((F.col("country") == "UK") & (F.col("month") >= "2025-06"))
        .orderBy("month").show())

# ---- Running totals and moving averages (frames)
running = (Window.partitionBy("country").orderBy("month")
           .rowsBetween(Window.unboundedPreceding, Window.currentRow))
last3 = Window.partitionBy("country").orderBy("month").rowsBetween(-2, 0)

(monthly.withColumn("ytd_running", F.sum("revenue").over(running))
        .withColumn("avg_3m", F.round(F.avg("revenue").over(last3), 0))
        .filter(F.col("country") == "UK").orderBy("month").show(4))

# ---- Warning: a window with no partitionBy
w_all = Window.orderBy(F.desc("order_value"))
ranked = facts.withColumn("global_rank", F.row_number().over(w_all))
plan(ranked, keep=("Window [", "SinglePartition"))

# ---- Spark SQL: temp views and spark.sql
facts.createOrReplaceTempView("order_facts")

top = spark.sql("""
    WITH ranked AS (
        SELECT country, order_id, order_value,
               ROW_NUMBER() OVER (PARTITION BY country ORDER BY order_value DESC) AS rn
        FROM order_facts
    )
    SELECT country, order_id, order_value FROM ranked
    WHERE rn = 1 ORDER BY order_value DESC
""")
top.show(4)

# ---- Parameterised Spark SQL (no f-strings!)
orders.createOrReplaceTempView("orders")
status = "returned"                      # e.g. from a job parameter

q = spark.sql("""
    SELECT channel, count(*) AS orders
    FROM orders
    WHERE status = :status
    GROUP BY channel ORDER BY orders DESC
""", args={"status": status})
q.show()

