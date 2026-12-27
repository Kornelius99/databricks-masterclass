"""Lakehouse Lab · Data Engineering Full Course · FL07
Nested JSON web events: corrupt records, structs, arrays, a funnel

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

# %% Read with a schema and keep corrupt lines
schema = """event_id long, customer_id long, ts timestamp, type string,
            device struct<os: string, app_version: string>, tags array<string>, _corrupt_record string"""
ev = (spark.read.schema(schema).option("mode", "PERMISSIVE")
      .option("columnNameOfCorruptRecord", "_corrupt_record").json(f"{DATA}/web_events.jsonl")).cache()
bad = ev.filter(F.col("_corrupt_record").isNotNull())
print("lines read", ev.count(), "| corrupt", bad.count())
for r in bad.select("_corrupt_record").collect(): print("  ", r[0][:90])

# %% Structs: dot notation; arrays: size and explode
good = ev.filter(F.col("_corrupt_record").isNull()).drop("_corrupt_record")
flat = good.select("event_id", "customer_id", "ts", "type", F.col("device.os").alias("os"),
                   F.col("device.app_version").alias("app_version"), "tags", F.size("tags").alias("n_tags"))
flat.show(4, truncate=False)
tags = flat.select("event_id", F.explode("tags").alias("tag"))
print("events", flat.count(), "| no tags", flat.filter("n_tags = 0").count(), "| event-tag rows", tags.count())

# %% Explode keeps or drops empties: explode vs explode_outer
a = flat.select("event_id", F.explode("tags")).select("event_id").distinct().count()
b = flat.select("event_id", F.explode_outer("tags")).select("event_id").distinct().count()
print(f"events after explode {a} | after explode_outer {b} | total events {flat.count()}")

# %% The funnel: page view → cart → checkout → purchase
steps = ["page_view", "add_to_cart", "checkout", "purchase"]
f = (flat.groupBy("type").count().toPandas().set_index("type")["count"].reindex(steps))
prev = None
for s in steps:
    step = f"{100 * f[s] / prev:5.1f}% of previous" if prev else ""
    print(f"{s:12} {f[s]:>6}  {step}"); prev = f[s]
print(f"overall conversion {100 * f['purchase'] / f['page_view']:.1f}%")

# %% Conversion by device and by tag
by = lambda col_df, key: (col_df.groupBy(key).agg(F.sum(F.when(F.col("type") == "page_view", 1).otherwise(0)).alias("views"),
                                                 F.sum(F.when(F.col("type") == "purchase", 1).otherwise(0)).alias("purchases"))
                          .withColumn("conv_pct", F.round(100 * F.col("purchases") / F.col("views"), 2)).orderBy(F.desc("conv_pct")))
by(flat, "os").show()
by(flat.select("type", F.explode("tags").alias("tag")), "tag").show()
