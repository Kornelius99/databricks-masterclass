# Databricks Data Engineer Associate Exam Prep · Section 6: troubleshooting, monitoring and optimisation: Spark UI, pruning, skew, liquid clustering
# The code from the video, in the order it is shown.

# ---- Live: partition pruning
df = spark.table("sales_by_day").where("order_date = DATE'2026-12-05'")
print("rows:", df.count())
plan(df, keep=["Scan", "PartitionFilters"])

# ---- Liquid clustering
spark.sql("CREATE TABLE sales_clustered (order_id BIGINT, customer_id STRING, amount DOUBLE) USING DELTA CLUSTER BY (customer_id)")
spark.sql("INSERT INTO sales_clustered SELECT id, concat('C', id % 500), id % 97 FROM range(100000)")
spark.sql("OPTIMIZE sales_clustered")
spark.sql("DESCRIBE DETAIL sales_clustered").select("clusteringColumns", "numFiles").show()

