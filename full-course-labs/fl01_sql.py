"""Lakehouse Lab · Data Engineering Full Course · FL01
SQL on ShopFlow: revenue, top customers, the order funnel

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

# %% Load ShopFlow as tables
from shop import load
t = load(spark)                                    # reads the 5 CSVs with explicit schemas, registers SQL views
for name, df in t.items(): print(f"{name:12} {df.count():>6} rows")

# %% Monthly revenue (completed orders only)
spark.sql("""
SELECT date_format(o.order_ts, 'yyyy-MM') AS month,
       count(DISTINCT o.order_id)          AS orders,
       round(sum(i.quantity * p.unit_price * (1 - i.discount_pct / 100)), 2) AS revenue
FROM orders o
JOIN order_items i ON i.order_id = o.order_id
JOIN products p    ON p.product_id = i.product_id
WHERE o.status = 'completed'
GROUP BY 1 ORDER BY 1
""").show(30)

# %% Top 5 customers by revenue
spark.sql("""
SELECT c.customer_id, c.first_name || ' ' || c.last_name AS name, c.country,
       count(DISTINCT o.order_id) AS orders,
       round(sum(i.quantity * p.unit_price * (1 - i.discount_pct / 100)), 2) AS revenue
FROM customers c
JOIN orders o      ON o.customer_id = c.customer_id AND o.status = 'completed'
JOIN order_items i ON i.order_id = o.order_id
JOIN products p    ON p.product_id = i.product_id
GROUP BY 1, 2, 3 ORDER BY revenue DESC LIMIT 5
""").show(30)

# %% The order status funnel by channel
spark.sql("""
SELECT channel, count(*) AS orders,
       round(100 * avg(CASE WHEN status = 'completed' THEN 1 ELSE 0 END), 1) AS completed_pct,
       round(100 * avg(CASE WHEN status = 'cancelled' THEN 1 ELSE 0 END), 1) AS cancelled_pct,
       round(100 * avg(CASE WHEN status NOT IN ('completed', 'cancelled') THEN 1 ELSE 0 END), 1) AS other_pct
FROM orders GROUP BY channel ORDER BY orders DESC
""").show(30)

# %% Check: does monthly revenue add up?
by_month = spark.sql("""SELECT sum(i.quantity * p.unit_price * (1 - i.discount_pct / 100)) AS r FROM orders o
                        JOIN order_items i USING (order_id) JOIN products p USING (product_id) WHERE o.status = 'completed'""").first().r
lines = spark.sql("SELECT count(*) FROM order_items i LEFT ANTI JOIN products p USING (product_id)").first()[0]
print(f"total completed revenue {by_month:,.2f} | order lines with no product: {lines}")
