# PySpark for Data Engineers · Module 7: Performance II (data skew and salting, UDFs vs built-ins, small files)
# The code from the video, in the order it is shown.

# ---- Skew: one key, half the data
# simulate a real-world hot key: half of all events have customer_id 0 (e.g. 'unknown' or a bot)
skewed = events.withColumn("customer_id",
             F.when(F.rand(42) < 0.5, F.lit(0)).otherwise(F.col("customer_id")))

sizes = (skewed.repartition(8, "customer_id")
               .groupBy(F.spark_partition_id().alias("partition")).count()
               .orderBy("partition"))
sizes.show()

# ---- Fix 1: salting
SALT = 8
salted = skewed.withColumn("salt", (F.rand(7) * SALT).cast("int"))

(salted.repartition(8, "customer_id", "salt")
       .groupBy(F.spark_partition_id().alias("partition")).count()
       .agg(F.max("count").alias("biggest"), F.min("count").alias("smallest")).show())

spend = (salted.groupBy("customer_id", "salt").agg(F.sum("amount").alias("part"))   # stage 1
               .groupBy("customer_id").agg(F.round(F.sum("part"), 2).alias("spend")))  # stage 2
print("customer 0:", spend.filter("customer_id = 0").first()["spend"])
print("check:     ", round(skewed.filter("customer_id = 0").agg(F.sum("amount")).first()[0], 2))

# ---- Python UDF vs pandas UDF vs built-in
from pyspark.sql.functions import udf, pandas_udf
import pandas as pd, numpy as np

@udf("string")
def band_udf(amount):                       # runs once per row, in Python
    return "high" if amount is not None and amount >= 300 else "low"

@pandas_udf("string")
def band_pandas(amount: pd.Series) -> pd.Series:    # runs per batch, vectorised
    return pd.Series(np.where(amount >= 300, "high", "low"))

builtin = F.when(F.col("amount") >= 300, "high").otherwise("low")   # stays in the JVM

run = lambda c: events.groupBy(c.alias("band")).count().collect()
for name, col in [("Python UDF", band_udf("amount")), ("pandas UDF", band_pandas("amount")),
                  ("built-in", builtin)]:
    print(f"{name:11} {timed(lambda: run(col))[0]:.2f}s")

# ---- The small files problem
files = glob.glob("out/events_by_date/*/*.parquet")
avg_kb = sum(os.path.getsize(f) for f in files) / len(files) / 1024
print(f"partitioned by day: {len(files)} files, avg {avg_kb:.0f} KB each")
t_small, _ = timed(lambda: spark.read.parquet("out/events_by_date").agg(F.sum("amount")).collect())

(spark.read.parquet("out/events_by_date")
      .repartition("event_date")                      # one task per day
      .write.mode("overwrite").partitionBy("event_date").parquet("out/events_compact"))
files2 = glob.glob("out/events_compact/*/*.parquet")
t_big, _ = timed(lambda: spark.read.parquet("out/events_compact").agg(F.sum("amount")).collect())
print(f"after compaction:   {len(files2)} files")
print(f"full scan: {t_small:.2f}s before, {t_big:.2f}s after")

