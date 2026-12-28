# PySpark for Data Engineers · Module 5: Cleaning data, dates, and nested JSON (structs, arrays, explode)
# The code from the video, in the order it is shown.

# ---- Clean text with built-in functions
raw = spark.read.csv("messy_customers.csv", header=True)     # all strings

clean = (raw
    .withColumn("full_name", F.initcap(F.regexp_replace(F.trim("full_name"), r"\s+", " ")))
    .withColumn("email", F.lower(F.trim("email")))
    .withColumn("country_key", F.lower(F.trim("country"))))
clean.select("full_name", "email", "country_key").show(10, truncate=False)

# ---- Map categories with a join (and catch unmapped)
country_map = spark.createDataFrame(
    [("india", "India"), ("usa", "USA"), ("u.s.a", "USA"), ("uk", "UK"),
     ("united kingdom", "UK"), ("uae", "UAE"), ("china", "China"), ("germany", "Germany")],
    "country_key STRING, country_std STRING")

mapped = clean.join(F.broadcast(country_map), "country_key", "left")
unmapped = mapped.filter(F.col("country_std").isNull()).select("country_key").distinct()
print("unmapped:", [r.country_key for r in unmapped.collect()])
mapped.groupBy("country_std").count().orderBy(F.desc("count")).show()

# ---- Spark 4 is strict: ANSI mode
print("ANSI mode:", spark.conf.get("spark.sql.ansi.enabled"))
try:
    raw.select(F.to_date("signup_date", "yyyy-MM-dd")).collect()
except Exception as e:
    import re
    print(re.search(r"\[CANNOT_PARSE_TIMESTAMP\][^.]*\.", str(e)).group(0))

# ---- Dates done right: try_to_date with explicit formats
parsed = F.coalesce(F.try_to_date("signup_date", "yyyy-MM-dd"),
                    F.try_to_date("signup_date", "dd/MM/yyyy"),
                    F.try_to_date("signup_date", "yyyy/MM/dd"))
dated = mapped.withColumn("signup", parsed)
dated.select("full_name", "signup_date", "signup").show(10)
print("unparsed:", dated.filter(F.col("signup").isNull()).count())

# ---- Deduplicate deterministically
from pyspark.sql import Window

w = Window.partitionBy("email").orderBy(F.col("signup").asc_nulls_last(), "full_name")
deduped = (dated.filter(F.col("email").rlike(r"^[^@\s]+@[^@\s]+\.[a-z]{2,}$"))
                .withColumn("rn", F.row_number().over(w))
                .filter("rn = 1").drop("rn"))

print(raw.count(), "->", deduped.count(), "rows")
deduped.select("full_name", "email", "country_std", "signup").orderBy("full_name").show(truncate=False)

# ---- Read JSON with a schema and catch corrupt records
schema = """event_id LONG, customer_id INT, ts STRING, type STRING,
            device STRUCT<os: STRING, app_version: STRING>,
            tags ARRAY<STRING>, _corrupt_record STRING"""
events = (spark.read.schema(schema)
          .option("columnNameOfCorruptRecord", "_corrupt_record")
          .json("web_events.jsonl")
          .cache())

bad = events.filter(F.col("_corrupt_record").isNotNull())
print(events.count(), "lines,", bad.count(), "corrupt")
bad.select("_corrupt_record").show(truncate=70)

# ---- Structs: dot notation
good = events.filter(F.col("_corrupt_record").isNull()).drop("_corrupt_record")

(good.groupBy("device.os")
     .agg(F.count("*").alias("events"),
          F.countDistinct("customer_id").alias("users"),
          F.sum(F.col("customer_id").isNull().cast("int")).alias("anonymous"))
     .orderBy("os").show())

# ---- Arrays: explode vs explode_outer
print("events:              ", good.count())
print("explode(tags):       ", good.select(F.explode("tags")).count())
print("explode_outer(tags): ", good.select(F.explode_outer("tags")).count())
print("events with no tags: ", good.filter(F.size("tags") == 0).count())

(good.select("event_id", F.explode("tags").alias("tag"))
     .groupBy("tag").count().orderBy(F.desc("count")).show())

