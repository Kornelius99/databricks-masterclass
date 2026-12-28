# PySpark for Data Engineers · Module 9: Structured Streaming basics (incremental processing, checkpoints, windows)
# The code from the video, in the order it is shown.

# ---- Simulate files landing, then start a stream
os.makedirs("out/stream/landing", exist_ok=True)
for month in ["2024-06", "2024-07"]:                      # two files have arrived
    with open(f"out/stream/landing/events_{month}.json", "w") as f:
        f.writelines(by_month[month])

schema = """event_id LONG, customer_id INT, ts TIMESTAMP, type STRING,
            device STRUCT<os: STRING, app_version: STRING>, tags ARRAY<STRING>"""

def ingest():
    q = (spark.readStream.schema(schema).json("out/stream/landing")
              .withColumn("os", F.col("device.os")).drop("device")
              .writeStream.format("parquet")
              .option("path", "out/stream/bronze")
              .option("checkpointLocation", "out/stream/_checkpoints/bronze")
              .trigger(availableNow=True)
              .start())
    q.awaitTermination()
    return q.lastProgress["numInputRows"] if q.lastProgress else 0

print("run 1 processed:", ingest(), "rows; bronze now has",
      spark.read.parquet("out/stream/bronze").count())

# ---- New file arrives: only new data is processed
with open("out/stream/landing/events_2024-08.json", "w") as f:    # August lands
    f.writelines(by_month["2024-08"])

print("run 2 processed:", ingest(), "rows; bronze now has",
      spark.read.parquet("out/stream/bronze").count())
print("run 3 processed:", ingest(), "rows; bronze now has",
      spark.read.parquet("out/stream/bronze").count())

# ---- Event-time windows and watermarks
daily = (spark.readStream.schema(schema).json("out/stream/landing")
              .withWatermark("ts", "1 day")
              .groupBy(F.window("ts", "1 day"), "type")
              .count())

q = (daily.writeStream.outputMode("complete").format("memory")
          .queryName("daily_counts").trigger(availableNow=True).start())
q.awaitTermination()

spark.sql("""SELECT window.start AS day, type, count FROM daily_counts
             WHERE window.start >= '2024-08-29' ORDER BY type""").show(truncate=False)

