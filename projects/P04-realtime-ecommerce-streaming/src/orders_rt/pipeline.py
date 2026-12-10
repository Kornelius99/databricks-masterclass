"""Real-time order events with Spark Structured Streaming and Delta Lake.

Three streaming queries, each restartable from its checkpoint:

  1. bronze     JSON files -> bronze_events          (file source locally, Auto Loader on Databricks; bad lines kept)
  2. silver     bronze_events -> foreachBatch:
                  silver_quarantine   bad lines with a reason              (MERGE insert-only on a row hash)
                  silver_events       one row per event_id                 (MERGE insert-only)
                  silver_orders       current status per order             (MERGE, newer event wins: out-of-order safe)
                  gold_sales_10min    EXACT paid sales per 10-minute window (only the windows this batch touched are recomputed)
  3. live       bronze_events -> watermark 20 min -> dropDuplicatesWithinWatermark -> window(10 min)
                  gold_live_sales_10min  fast, bounded state, append mode; events later than the watermark are dropped

Every foreachBatch write is insert-only or keyed, so a retried micro-batch changes nothing.
"""
from __future__ import annotations

import argparse
import os

from pyspark.sql import DataFrame, Window
from pyspark.sql import functions as F
from pyspark.sql.types import StringType, StructField, StructType

from orders_rt.lake import Lake, get_spark

EVENT_TYPES = {"created": 1, "paid": 2, "shipped": 3, "cancelled": 4}   # rank breaks timestamp ties
WATERMARK = "20 minutes"
WINDOW = "10 minutes"
FIELDS = ["event_id", "order_id", "event_type", "event_ts", "customer_id", "amount", "country", "channel"]
RAW_SCHEMA = StructType([StructField(c, StringType()) for c in FIELDS] + [StructField("_corrupt_record", StringType())])


# ---------------------------------------------------------------- 1. bronze
def bronze_query(lake: Lake, landing: str, checkpoints: str, autoloader: bool = False):
    if autoloader:   # Databricks: Auto Loader tracks files in the checkpoint and scales to millions of files
        src = (lake.spark.readStream.format("cloudFiles").option("cloudFiles.format", "json")
               .option("cloudFiles.schemaLocation", os.path.join(checkpoints, "bronze_schema"))
               .option("cloudFiles.maxFilesPerTrigger", 1)
               .schema(RAW_SCHEMA).option("columnNameOfCorruptRecord", "_corrupt_record").load(landing))
    else:
        src = (lake.spark.readStream.schema(RAW_SCHEMA).option("maxFilesPerTrigger", 1)
               .option("mode", "PERMISSIVE").option("columnNameOfCorruptRecord", "_corrupt_record").json(landing))
    df = (src.withColumn("_source_file", F.regexp_extract(F.col("_metadata.file_path"), r"([^/]+)$", 1))
          .withColumn("_arrival_ts", F.to_timestamp(F.regexp_extract("_source_file", r"(\d{8}T\d{4})", 1), "yyyyMMdd'T'HHmm"))
          .withColumn("_ingested_at", F.current_timestamp()))

    def write(batch: DataFrame, batch_id: int) -> None:
        # one Delta commit per file batch; txnVersion makes a retried batch a no-op
        w = (batch.coalesce(1).write.format("delta").mode("append")
             .option("txnAppId", "bronze_events").option("txnVersion", batch_id))
        w.saveAsTable(lake._table("bronze_events")) if lake.catalog else w.save(lake._path("bronze_events"))

    return (df.writeStream.queryName("bronze").foreachBatch(write)
            .option("checkpointLocation", os.path.join(checkpoints, "bronze")).trigger(availableNow=True).start())


# ---------------------------------------------------------------- shared parsing
def parse(df: DataFrame) -> DataFrame:
    """Typed columns + reject_reason (null when the row is usable)."""
    t = (df.withColumn("event_ts_t", F.to_timestamp("event_ts"))
         .withColumn("amount_d", F.expr("try_cast(amount AS DECIMAL(12,2))"))
         .withColumn("reject_reason",
                     F.when(F.col("_corrupt_record").isNotNull(), "corrupt_json")
                      .when(F.col("event_id").isNull(), "missing_event_id")
                      .when(F.col("order_id").isNull(), "missing_order_id")
                      .when(~F.col("event_type").isin(*EVENT_TYPES), "unknown_event_type")
                      .when(F.col("event_ts_t").isNull(), "bad_timestamp")
                      .when(F.col("amount_d").isNull(), "amount_not_numeric")))
    rank = F.create_map(*[x for k, v in EVENT_TYPES.items() for x in (F.lit(k), F.lit(v))])
    return t.withColumn("status_rank", rank[F.col("event_type")])


# ---------------------------------------------------------------- 2. silver (foreachBatch)
def process_silver_batch(lake: Lake, batch: DataFrame, batch_id: int) -> None:
    batch = parse(batch).persist()
    try:
        _quarantine(lake, batch)
        new = _events(lake, batch)
        if new is not None:
            _orders(lake, new)
            _exact_sales(lake, new)
    finally:
        batch.unpersist()


def _merge_insert_only(lake: Lake, df: DataFrame, name: str, key: str) -> None:
    if not lake.exists(name):
        lake.write(df, name)
        return
    lake.delta(name).alias("t").merge(df.alias("s"), f"t.{key} = s.{key}").whenNotMatchedInsertAll().execute()


def _quarantine(lake: Lake, batch: DataFrame) -> None:
    bad = (batch.where("reject_reason IS NOT NULL")
           .select(F.sha2(F.concat_ws("|", "_source_file", F.coalesce("_corrupt_record", F.to_json(F.struct(*FIELDS)))), 256).alias("row_key"),
                   "event_id", "order_id", "event_type", F.coalesce("_corrupt_record", F.to_json(F.struct(*FIELDS))).alias("raw"),
                   "reject_reason", "_source_file", "_arrival_ts")
           .dropDuplicates(["row_key"]))
    if not bad.isEmpty() or not lake.exists("silver_quarantine"):
        _merge_insert_only(lake, bad, "silver_quarantine", "row_key")


def _events(lake: Lake, batch: DataFrame) -> DataFrame | None:
    good = (batch.where("reject_reason IS NULL")
            .select("event_id", "order_id", "event_type", "status_rank", F.col("event_ts_t").alias("event_ts"),
                    "customer_id", F.col("amount_d").alias("amount"), "country", "channel", "_source_file", "_arrival_ts")
            .withColumn("arrival_delay_min", ((F.col("_arrival_ts").cast("long") - F.col("event_ts").cast("long")) / 60).cast("int"))
            .withColumn("_rn", F.row_number().over(Window.partitionBy("event_id").orderBy("_arrival_ts")))
            .where("_rn = 1").drop("_rn"))
    if lake.exists("silver_events"):
        new = good.join(lake.read("silver_events").select("event_id"), "event_id", "left_anti")
    else:
        new = good
    new = new.localCheckpoint()                       # freeze it: after the MERGE the anti-join would return nothing
    if new.isEmpty() and lake.exists("silver_events"):
        return None
    _merge_insert_only(lake, new, "silver_events", "event_id")
    return new


def _orders(lake: Lake, new: DataFrame) -> None:
    """Current state per order. An event only changes the status if it is newer than what we have,
    so `paid` arriving after `shipped` can't move an order backwards."""
    w = Window.partitionBy("order_id").orderBy(F.col("event_ts").desc(), F.col("status_rank").desc())
    latest = (new.withColumn("_rn", F.row_number().over(w))
              .withColumn("n_events", F.count("*").over(Window.partitionBy("order_id")))
              .where("_rn = 1")
              .select("order_id", "customer_id", "country", "channel", "amount",
                      F.col("event_type").alias("status"), "status_rank", F.col("event_ts").alias("last_event_ts"), "n_events"))
    if not lake.exists("silver_orders"):
        lake.write(latest, "silver_orders")
        return
    newer = "s.last_event_ts > t.last_event_ts OR (s.last_event_ts = t.last_event_ts AND s.status_rank > t.status_rank)"
    (lake.delta("silver_orders").alias("t").merge(latest.alias("s"), "t.order_id = s.order_id")
     .whenMatchedUpdate(condition=newer, set={"status": "s.status", "status_rank": "s.status_rank",
                                              "last_event_ts": "s.last_event_ts", "n_events": "t.n_events + s.n_events"})
     .whenMatchedUpdate(set={"n_events": "t.n_events + s.n_events"})
     .whenNotMatchedInsertAll().execute())


def _exact_sales(lake: Lake, new: DataFrame) -> None:
    """Recompute only the 10-minute windows that this batch touched, from silver. Any lateness is fine."""
    touched = (new.where("event_type = 'paid'")
               .select(F.window("event_ts", WINDOW).start.alias("window_start")).distinct())
    if touched.isEmpty():
        return
    paid = lake.read("silver_events").where("event_type = 'paid'").withColumn("window_start", F.window("event_ts", WINDOW).start)
    agg = (paid.join(touched, "window_start")
           .groupBy("window_start")
           .agg(F.count("*").alias("paid_orders"), F.sum("amount").alias("paid_amount"))
           .withColumn("window_end", F.col("window_start") + F.expr(f"INTERVAL {WINDOW}"))
           .withColumn("updated_at", F.current_timestamp()))
    if not lake.exists("gold_sales_10min"):
        lake.write(agg, "gold_sales_10min")
        return
    (lake.delta("gold_sales_10min").alias("t").merge(agg.alias("s"), "t.window_start = s.window_start")
     .whenMatchedUpdateAll().whenNotMatchedInsertAll().execute())


def silver_query(lake: Lake, checkpoints: str):
    return (lake.read_stream("bronze_events", maxFilesPerTrigger=1).writeStream.queryName("silver")
            .foreachBatch(lambda b, i: process_silver_batch(lake, b, i))
            .option("checkpointLocation", os.path.join(checkpoints, "silver")).trigger(availableNow=True).start())


# ---------------------------------------------------------------- 3. live (watermark)
def live_query(lake: Lake, checkpoints: str):
    paid = (parse(lake.read_stream("bronze_events", maxFilesPerTrigger=1))
            .where("reject_reason IS NULL AND event_type = 'paid'")
            .select("event_id", F.col("event_ts_t").alias("event_ts"), F.col("amount_d").alias("amount")))
    live = (paid.withWatermark("event_ts", WATERMARK)
            .dropDuplicatesWithinWatermark(["event_id"])
            .groupBy(F.window("event_ts", WINDOW))
            .agg(F.count("*").alias("paid_orders"), F.sum("amount").alias("paid_amount"))
            .select(F.col("window.start").alias("window_start"), F.col("window.end").alias("window_end"),
                    "paid_orders", "paid_amount"))
    w = (live.writeStream.queryName("live").format("delta").outputMode("append")
         .option("checkpointLocation", os.path.join(checkpoints, "live")).trigger(availableNow=True))
    return w.toTable(lake._table("gold_live_sales_10min")) if lake.catalog else w.start(lake._path("gold_live_sales_10min"))


# ---------------------------------------------------------------- run + monitoring
def _log_progress(lake: Lake, q) -> int:
    rows = [(q.name, p["batchId"], p["numInputRows"], p.get("eventTime", {}).get("watermark"),
             p.get("durationMs", {}).get("triggerExecution"), p["timestamp"]) for p in q.recentProgress]
    if rows:
        df = lake.spark.createDataFrame(rows, "query string, batch_id long, input_rows long, watermark string, "
                                              "duration_ms long, progress_ts string")
        lake.write(df, "ops_stream_progress", mode="append")
    return sum(r[2] for r in rows)


def run(lake: Lake, landing: str, checkpoints: str, autoloader: bool = False) -> dict:
    """Process everything that has arrived, then stop (availableNow). Schedule it every few minutes,
    or switch the trigger to processingTime for an always-on stream: the code is the same."""
    out = {}
    q = bronze_query(lake, landing, checkpoints, autoloader)
    q.awaitTermination()
    out["bronze_rows"] = _log_progress(lake, q)
    if not lake.exists("bronze_events"):
        return out
    for name, start in (("silver", silver_query), ("live", live_query)):
        q = start(lake, checkpoints)
        q.awaitTermination()
        out[f"{name}_rows"] = _log_progress(lake, q)
    return out


def main(argv=None) -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--landing", default="landing/events")
    ap.add_argument("--root", default="lakehouse")
    ap.add_argument("--checkpoints", default=None, help="default: <root>/_checkpoints")
    ap.add_argument("--catalog", help="catalog.schema on Databricks (uses Auto Loader)")
    a = ap.parse_args(argv)
    lake = Lake(get_spark(), root=None if a.catalog else a.root, catalog=a.catalog)
    cps = a.checkpoints or os.path.join(a.root, "_checkpoints")
    print(run(lake, a.landing, cps, autoloader=bool(a.catalog)))


if __name__ == "__main__":
    main()
