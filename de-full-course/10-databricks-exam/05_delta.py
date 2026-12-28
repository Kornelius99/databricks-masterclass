# Databricks Data Engineer Associate Exam Prep · Section 3 (cont.): Delta Lake: history, time travel, RESTORE, OPTIMIZE, VACUUM, change data feed (live)
# The code from the video, in the order it is shown.

# ---- Every write is a version
spark.sql("INSERT INTO orders VALUES (1, 'placed', 20.0), (2, 'placed', 35.0)")
spark.sql("UPDATE orders SET status = 'shipped' WHERE order_id = 1")
spark.sql("DELETE FROM orders WHERE order_id = 2")
spark.sql("DESCRIBE HISTORY orders").select("version", "operation").orderBy("version").show()

# ---- Time travel and RESTORE
spark.sql("SELECT * FROM orders VERSION AS OF 1 ORDER BY order_id").show()
spark.sql("RESTORE TABLE orders TO VERSION AS OF 1")
spark.sql("SELECT * FROM orders ORDER BY order_id").show()

# ---- Small files: OPTIMIZE
for i in range(10, 30):
    spark.sql(f"INSERT INTO orders VALUES ({i}, 'placed', {i}.0)")
files = lambda: spark.sql("DESCRIBE DETAIL orders").first()["numFiles"]
print("files before:", files())
spark.sql("OPTIMIZE orders ZORDER BY (order_id)").select("metrics.numFilesAdded", "metrics.numFilesRemoved").show()
print("files after:", files())

# ---- VACUUM and the change data feed
spark.sql("VACUUM orders RETAIN 168 HOURS")
(spark.read.format("delta").option("readChangeFeed", "true").option("startingVersion", 2)
     .table("orders").where("_change_type != 'update_preimage'")
     .select("order_id", "status", "_change_type", "_commit_version").orderBy("_commit_version").show(6))

