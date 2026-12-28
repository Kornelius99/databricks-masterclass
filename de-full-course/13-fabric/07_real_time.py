# Microsoft Fabric · Module 7: Real-Time Intelligence: Eventstream, Eventhouse, KQL and Spark Structured Streaming
# The code from the video, in the order it is shown.

# ---- Stream the click files into bronze
def load_bronze():
    q = (spark.readStream.schema(schema).json("Files/landing/clicks/")
              .withColumn("_source_file", F.col("_metadata.file_name"))
              .writeStream.format("delta")
              .option("checkpointLocation", "checkpoints/clicks_bronze")
              .trigger(availableNow=True)
              .toTable("clicks_raw"))
    q.awaitTermination()
    print("rows in this run:", q.lastProgress["numInputRows"],
          "| total in clicks_raw:", spark.table("clicks_raw").count())

load_bronze()

# ---- New events arrive: the checkpoint remembers
land("batch_0902", [("e7", "C3", "/cart",     "2026-12-16T09:02:05Z"),
                    ("e6", "C1", "/cart",     "2026-12-16T09:01:55Z"),   # re-sent duplicate
                    ("e8", "C2", "/checkout", "2026-12-16T09:02:30Z"),
                    ("e9", "C4", "/home",     "2026-12-16T09:00:59Z")])  # late event
load_bronze()
load_bronze()     # run again: nothing new

# ---- Silver: foreachBatch + MERGE removes duplicates
spark.sql(f"CREATE TABLE IF NOT EXISTS clicks ({schema}) USING DELTA")

def upsert_batch(batch_df, batch_id):
    new = batch_df.dropDuplicates(["event_id"]).select("event_id", "user_id", "page", "event_ts")
    (DeltaTable.forName(spark, "clicks").alias("t")
        .merge(new.alias("s"), "t.event_id = s.event_id")
        .whenNotMatchedInsertAll().execute())

(spark.readStream.table("clicks_raw").writeStream
      .foreachBatch(upsert_batch)
      .option("checkpointLocation", "checkpoints/clicks_silver")
      .trigger(availableNow=True).start().awaitTermination())

print("bronze rows:", spark.table("clicks_raw").count(), "| silver events:", spark.table("clicks").count())

