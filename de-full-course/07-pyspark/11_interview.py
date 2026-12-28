# PySpark for Data Engineers · Module 11: Spark interview questions, coding challenges and next steps
# The code from the video, in the order it is shown.

# ---- Live challenge 1: average days between orders
completed = orders.filter(F.col("status") == "completed")

# "For customers with 10+ completed orders: average days between orders"
gaps = (completed
    .withColumn("prev_ts", F.lag("order_ts").over(Window.partitionBy("customer_id").orderBy("order_ts")))
    .withColumn("days_since_prev", F.datediff("order_ts", "prev_ts")))

(gaps.groupBy("customer_id")
     .agg(F.count("*").alias("orders"),
          F.round(F.avg("days_since_prev"), 1).alias("avg_days_between"))
     .filter("orders >= 10")
     .orderBy("avg_days_between").show(5))

# ---- Live challenge 2: users active 3+ days in a row
days = (orders.select("customer_id", F.to_date("order_ts").alias("day")).distinct())
w = Window.partitionBy("customer_id").orderBy("day")

streaks = (days
    .withColumn("grp", F.date_sub("day", F.row_number().over(w)))     # gaps & islands
    .groupBy("customer_id", "grp")
    .agg(F.count("*").alias("streak"), F.min("day").alias("start"), F.max("day").alias("end"))
    .filter("streak >= 3")
    .orderBy(F.desc("streak"), "customer_id"))
streaks.select("customer_id", "start", "end", "streak").show(5)

