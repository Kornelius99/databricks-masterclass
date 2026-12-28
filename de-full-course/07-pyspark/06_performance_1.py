# PySpark for Data Engineers · Module 6: Performance I (file formats, pruning, shuffles, AQE, caching)
# The code from the video, in the order it is shown.

# ---- Lever 1: CSV vs Parquet (column pruning)
csv = spark.read.csv("events_big.csv", header=True, schema=SCH)
pq = spark.read.parquet("out/events_parquet")

q = lambda df: df.groupBy("event_type").agg(F.sum("amount")).collect()
t_csv, _ = timed(lambda: q(csv))
t_pq, _ = timed(lambda: q(pq))
print(f"CSV:     {t_csv:.2f}s   (parses every line, every column)")
print(f"Parquet: {t_pq:.2f}s   (reads only event_type and amount)")
print(f"size on disk: CSV {os.path.getsize('events_big.csv')/1e6:.0f} MB, Parquet "
      f"{sum(f.stat().st_size for f in os.scandir('out/events_parquet'))/1e6:.0f} MB")

# ---- Lever 1: partition pruning
by_date = spark.read.parquet("out/events_by_date")       # folders: event_date=2024-03-15/...
day = by_date.filter(F.col("event_date") == "2024-03-15").agg(F.sum("amount"))

t_scan, r1 = timed(lambda: csv.filter(F.to_date("event_ts") == "2024-03-15").agg(F.sum("amount")).collect())
t_prune, r2 = timed(lambda: day.collect())
print(f"scan everything: {t_scan:.2f}s   partition pruning: {t_prune:.2f}s   same answer: {r1 == r2}")
plan(day, keep=("Scan",))

# ---- Lever 3: shuffle partitions and AQE
spark.conf.set("spark.sql.adaptive.enabled", "false")
agg = csv.groupBy("event_type").count()
t_off, _ = timed(agg.collect)
n_off = agg.rdd.getNumPartitions()

spark.conf.set("spark.sql.adaptive.enabled", "true")
agg = csv.groupBy("event_type").count()
t_on, _ = timed(agg.collect)
n_on = agg.rdd.getNumPartitions()
print(f"AQE off: {n_off} shuffle partitions, {t_off:.2f}s")
print(f"AQE on:  {n_on} shuffle partition(s), {t_on:.2f}s")

# ---- repartition vs coalesce
print("start:          ", pq.rdd.getNumPartitions())
print("repartition(16):", pq.repartition(16).rdd.getNumPartitions())
print("coalesce(1):    ", pq.coalesce(1).rdd.getNumPartitions())
print("repartition by key:")
plan(pq.repartition(8, "customer_id"), keep=("Exchange",))
print("coalesce:")
plan(pq.coalesce(1), keep=("Coalesce",))

# ---- Lever 5: cache only what you reuse
daily = (csv.withColumn("day", F.to_date("event_ts"))
            .groupBy("customer_id", "day")
            .agg(F.sum("amount").alias("spend"), F.count("*").alias("events")))
repeat = lambda: daily.filter(F.col("events") > 1).count()
top = lambda: daily.agg(F.max("spend")).collect()

t1, _ = timed(repeat); t2, _ = timed(top)
print(f"no cache:   action 1 {t1:.2f}s, action 2 {t2:.2f}s   (each re-reads the CSV)")
daily.cache()
t3, _ = timed(repeat); t4, _ = timed(repeat); t5, _ = timed(top)
print(f"with cache: fill {t3:.2f}s, then action 1 {t4:.2f}s, action 2 {t5:.2f}s")
print("storage level:", daily.storageLevel)
_ = daily.unpersist()

