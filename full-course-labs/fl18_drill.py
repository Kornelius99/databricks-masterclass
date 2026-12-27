"""Lakehouse Lab · Data Engineering Full Course · FL18
Interview drill: 10 live coding questions on ShopFlow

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

# %% Q1 · Customers who never completed an order
from shop import load
t = load(spark)
done = t["orders"].filter("status = 'completed'")
t["customers"].join(done, "customer_id", "left_anti").select("customer_id", "first_name", "country").show()

# %% Q2 · The second most valuable order
spark.sql("""
WITH v AS (SELECT i.order_id, sum(i.quantity * p.unit_price * (1 - i.discount_pct / 100)) AS value
           FROM order_items i JOIN products p USING (product_id) JOIN orders o USING (order_id)
           WHERE o.status = 'completed' GROUP BY 1)
SELECT order_id, round(value, 2) AS value FROM (SELECT *, dense_rank() OVER (ORDER BY value DESC) AS rk FROM v) WHERE rk = 2
""").show(30)

# %% Q3 · Month-over-month revenue growth
spark.sql("""
WITH m AS (SELECT date_format(o.order_ts, 'yyyy-MM') AS month, sum(i.quantity * p.unit_price * (1 - i.discount_pct / 100)) AS rev
           FROM orders o JOIN order_items i USING (order_id) JOIN products p USING (product_id)
           WHERE o.status = 'completed' GROUP BY 1)
SELECT month, round(rev, 0) AS revenue,
       round(100 * (rev - lag(rev) OVER (ORDER BY month)) / lag(rev) OVER (ORDER BY month), 1) AS mom_pct
FROM m ORDER BY month DESC LIMIT 4
""").show(30)

# %% Q4 · The best-selling product in each country
spark.sql("""
WITH s AS (SELECT c.country, p.product_name, sum(i.quantity) AS units
           FROM customers c JOIN orders o USING (customer_id) JOIN order_items i USING (order_id) JOIN products p USING (product_id)
           WHERE o.status = 'completed' GROUP BY 1, 2)
SELECT country, product_name, units FROM (
  SELECT *, row_number() OVER (PARTITION BY country ORDER BY units DESC, product_name) AS rn FROM s) WHERE rn = 1
ORDER BY units DESC LIMIT 5
""").show(30)

# %% Q5 · Repeat purchase rate
spark.sql("""
WITH c AS (SELECT customer_id, count(*) AS n FROM orders WHERE status = 'completed' GROUP BY 1)
SELECT count(*) AS buyers, sum(CASE WHEN n >= 2 THEN 1 ELSE 0 END) AS repeat_buyers,
       round(100 * avg(CASE WHEN n >= 2 THEN 1 ELSE 0 END), 1) AS repeat_pct, max(n) AS max_orders
FROM c
""").show(30)

# %% Q6 · Customers who ordered in 3 consecutive months
spark.sql("""
WITH m AS (SELECT DISTINCT customer_id, trunc(order_ts, 'MM') AS month FROM orders WHERE status = 'completed'),
g AS (SELECT *, add_months(month, -row_number() OVER (PARTITION BY customer_id ORDER BY month)) AS grp FROM m),
runs AS (SELECT customer_id, grp, count(*) AS months FROM g GROUP BY 1, 2)
SELECT count(DISTINCT customer_id) AS customers_3_in_a_row, max(months) AS longest_run FROM runs WHERE months >= 3
""").show(30)

# %% Q7 · Share of revenue from the top 10% of customers
from pyspark.sql import Window
rev = (t["orders"].filter("status = 'completed'").join(t["order_items"], "order_id").join(t["products"], "product_id")
       .groupBy("customer_id").agg(F.sum(F.col("quantity") * F.col("unit_price") * (1 - F.col("discount_pct") / 100)).alias("rev")))
d = rev.withColumn("decile", F.ntile(10).over(Window.orderBy(F.desc("rev"))))
top = d.filter("decile = 1").agg(F.sum("rev")).first()[0]; allr = d.agg(F.sum("rev")).first()[0]
print(f"top 10% = {d.filter('decile = 1').count()} customers -> {100 * top / allr:.1f}% of revenue")

# %% Q8 · Count the NULLs in every column, without listing them
c = t["customers"]
c.select([F.sum(F.col(x).isNull().cast("int")).alias(x) for x in c.columns]).show()

# %% Q9 · Orders per channel per year, as a pivot
(t["orders"].withColumn("year", F.year("order_ts")).withColumn("channel", F.coalesce("channel", F.lit("unknown")))
   .groupBy("year").pivot("channel", ["web", "mobile", "store", "unknown"]).count().orderBy("year").show())

# %% Q10 · Days between signup and first completed order
spark.sql("""
WITH f AS (SELECT customer_id, min(order_ts) AS first_order FROM orders WHERE status = 'completed' GROUP BY 1)
SELECT count(*) AS customers,
       sum(CASE WHEN datediff(f.first_order, c.signup_date) < 0 THEN 1 ELSE 0 END) AS ordered_before_signup,
       percentile_approx(CASE WHEN datediff(f.first_order, c.signup_date) >= 0 THEN datediff(f.first_order, c.signup_date) END, 0.5) AS median_days
FROM customers c JOIN f USING (customer_id)
""").show(30)
