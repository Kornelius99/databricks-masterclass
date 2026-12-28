# PySpark for Data Engineers · Module 3: Aggregations and joins (broadcast, anti joins, fan-out)
# The code from the video, in the order it is shown.

# ---- groupBy + agg
lines = (items.join(products, on="product_id", how="left")
              .withColumn("revenue", F.col("quantity") * F.col("unit_price")
                                     * (1 - F.col("discount_pct"))))
(lines.groupBy("category")
      .agg(F.round(F.sum("revenue"), 0).alias("revenue"),
           F.sum("quantity").alias("units"),
           F.countDistinct("order_id").alias("orders"),
           F.round(F.avg("unit_price"), 2).alias("avg_price"))
      .orderBy(F.desc("revenue"))
      .show())

# ---- Join types
a = spark.createDataFrame([(1, "Ava"), (2, "Liam"), (3, "Zara")], "id INT, name STRING")
b = spark.createDataFrame([(1, 120.0), (1, 80.0), (4, 50.0)], "id INT, amount DOUBLE")

for how in ["inner", "left", "full", "left_semi", "left_anti"]:
    rows = a.join(b, "id", how).orderBy("id").collect()
    print(f"{how:10}", [tuple(r) for r in rows])

# ---- Broadcast joins: no shuffle for small tables
joined = items.join(products, "product_id")
plan(joined)
print("\nauto-broadcast below:", spark.conf.get("spark.sql.autoBroadcastJoinThreshold"))

# ---- Force a broadcast with a hint
big_join = orders.join(customers, "customer_id")
spark.conf.set("spark.sql.autoBroadcastJoinThreshold", -1)     # pretend it's too big
key_ops = ("Join", "Exchange", "Sort ", "Scan")
print("WITHOUT hint:"); plan(big_join, keep=key_ops)
print("\nWITH F.broadcast(customers):"); plan(orders.join(F.broadcast(customers), "customer_id"), keep=key_ops)
spark.conf.set("spark.sql.autoBroadcastJoinThreshold", 10 * 1024 * 1024)

# ---- Nulls never match in joins
left = spark.createDataFrame([(1, "UK"), (None, "?"), (3, "USA")], "k INT, country STRING")
right = spark.createDataFrame([(1, "a"), (None, "b")], "k INT, tag STRING")

print("==   :", left.join(right, left.k == right.k).count(), "match")
print("<=>  :", left.join(right, left.k.eqNullSafe(right.k)).count(), "matches")

# ---- Fan-out: check row counts around every join
completed = orders.filter(F.col("status") == "completed")
joined = completed.join(items, "order_id")

print("completed orders:", completed.count())
print("rows after join: ", joined.count())
joined.agg(F.count("order_id").alias("wrong"),
           F.countDistinct("order_id").alias("right")).show()

# ---- Ambiguous columns after a join
o = orders.alias("o"); c = customers.alias("c")
result = (o.join(c, F.col("o.customer_id") == F.col("c.customer_id"), "left")
           .select("o.order_id", "o.customer_id", "c.country", "o.status"))
result.show(3)
print(result.columns)

