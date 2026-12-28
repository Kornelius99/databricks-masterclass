# PySpark for Data Engineers · Module 2: DataFrame basics (read, schema, select, filter, withColumn)
# The code from the video, in the order it is shown.

# ---- Read a CSV: inferSchema vs an explicit schema
customers = spark.read.csv("customers.csv", header=True, inferSchema=True)
customers.printSchema()

orders = spark.read.csv("orders.csv", header=True,
    schema="order_id INT, customer_id INT, order_ts TIMESTAMP, status STRING, channel STRING")
print(orders.count(), "orders")

# ---- Explicit schemas silently null bad values
messy = spark.read.csv("messy_customers.csv", header=True,
    schema="full_name STRING, email STRING, country STRING, signup_date DATE")
messy.select("full_name", "signup_date").show(5)

try:
    (spark.read.option("mode", "FAILFAST")
         .csv("messy_customers.csv", header=True,
              schema="full_name STRING, email STRING, country STRING, signup_date DATE")
         .collect())
except Exception as e:
    import re
    print("FAILFAST:", re.search(r"Malformed records[^\n]{0,90}", str(e)).group(0))

# ---- select, filter and orderBy
(customers
    .filter((F.col("segment") == "business") & F.col("country").isin("India", "UK"))
    .select("customer_id", "first_name", "country")
    .orderBy("first_name", "customer_id")
    .show(5))

# ---- withColumn: new and derived columns
products = spark.read.csv("products.csv", header=True, inferSchema=True, escape='"')

(products
    .withColumn("margin", F.col("unit_price") - F.col("unit_cost"))
    .withColumn("margin_pct", F.round(100 * F.col("margin") / F.col("unit_price"), 1))
    .orderBy(F.desc("margin_pct"))
    .select("product_name", "unit_price", "margin", "margin_pct")
    .show(5, truncate=False))

# ---- when/otherwise, dates and casting
(orders
    .withColumn("order_date", F.to_date("order_ts"))
    .withColumn("order_month", F.date_format("order_ts", "yyyy-MM"))
    .withColumn("channel_group",
                F.when(F.col("channel") == "store", "offline")
                 .when(F.col("channel").isNull(), "unknown")
                 .otherwise("online"))
    .withColumn("order_id_str", F.col("order_id").cast("string"))
    .select("order_id", "order_date", "order_month", "channel", "channel_group")
    .show(5))

# ---- Counting and null checks
orders.select(
    F.count("*").alias("rows"),
    F.count("channel").alias("channel_not_null"),
    F.countDistinct("customer_id").alias("customers"),
    F.sum(F.col("channel").isNull().cast("int")).alias("channel_nulls"),
).show()

# ---- toPandas and collect: bringing data to the driver
small = (orders.groupBy("status").count()
               .orderBy(F.desc("count")))
pdf = small.toPandas()                 # OK: 4 rows
print(type(pdf).__name__); print(pdf)

first = orders.limit(2).collect()      # list of Row objects
print(first[0]["order_id"], first[0].status)

