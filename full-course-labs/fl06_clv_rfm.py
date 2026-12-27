"""Lakehouse Lab · Data Engineering Full Course · FL06
Joins + windows: customer lifetime value and RFM segments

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

# %% Per-customer facts (left join keeps everyone)
from shop import load
t = load(spark)
line_rev = (t["order_items"].join(t["products"], "product_id")
            .select("order_id", (F.col("quantity") * F.col("unit_price") * (1 - F.col("discount_pct") / 100)).alias("rev")))
order_rev = (t["orders"].filter("status = 'completed'").join(line_rev, "order_id")
             .groupBy("order_id", "customer_id", "order_ts").agg(F.sum("rev").alias("order_value")))
as_of = order_rev.agg(F.max("order_ts")).first()[0]
cust = (t["customers"].join(order_rev, "customer_id", "left")
        .groupBy("customer_id", "country", "segment")
        .agg(F.count("order_id").alias("frequency"), F.round(F.coalesce(F.sum("order_value"), F.lit(0)), 2).alias("monetary"),
             F.datediff(F.lit(as_of), F.max("order_ts")).alias("recency_days"), F.min("order_ts").alias("first_order")))
print("as of", as_of, "| customers", cust.count(), "| with no completed order", cust.filter("frequency = 0").count())
cust.orderBy(F.desc("monetary")).show(3)

# %% Scores 1–5 with ntile
from pyspark.sql import Window as Wn
active = cust.filter("frequency > 0")
scored = (active
          .withColumn("R", 6 - F.ntile(5).over(Wn.orderBy("recency_days")))   # recent = 5
          .withColumn("F", F.ntile(5).over(Wn.orderBy("frequency")))
          .withColumn("M", F.ntile(5).over(Wn.orderBy("monetary"))))
scored.groupBy("R").agg(F.count("*").alias("customers"), F.round(F.avg("recency_days"), 0).alias("avg_recency")).orderBy("R").show()

# %% Name the segments
seg = scored.withColumn("rfm_segment",
        F.when((F.col("R") >= 4) & (F.col("F") >= 4), "champions")
         .when((F.col("R") <= 2) & (F.col("F") >= 4), "at risk")
         .when(F.col("R") >= 4, "recent")
         .when(F.col("R") <= 2, "lapsing")
         .otherwise("steady"))
(seg.groupBy("rfm_segment").agg(F.count("*").alias("customers"), F.round(F.sum("monetary"), 0).alias("revenue"),
                                F.round(F.avg("monetary"), 0).alias("avg_value"))
    .withColumn("revenue_share_pct", F.round(100 * F.col("revenue") / F.sum("revenue").over(Wn.partitionBy()), 1))
    .orderBy(F.desc("revenue")).show())

# %% Check: every customer accounted for
n_all, n_seg, n_none = t["customers"].count(), seg.count(), cust.filter("frequency = 0").count()
rev_seg = seg.agg(F.sum("monetary")).first()[0]; rev_all = order_rev.filter("customer_id IS NOT NULL").agg(F.sum("order_value")).first()[0]
print(f"customers {n_all} = segmented {n_seg} + no orders {n_none} -> {'OK' if n_all == n_seg + n_none else 'MISMATCH'}")
print(f"segment revenue {rev_seg:,.2f} vs order revenue with a customer {rev_all:,.2f}")
