"""Fleet telemetry medallion. Cloud-agnostic: paths and catalog come from fleet.config, never from this file.

  bronze_telemetry      raw JSON + source file                    (only new files: ops_ingested_files)
  silver_quarantine     readings that fail validation, with reason
  silver_telemetry      one row per (device_id, ts)               (MERGE insert-only)
  gold_device_hourly    per truck per hour                        (rewritten for the dates that changed)
  gold_overheat_events  3+ readings in a row above 110 C           (gaps-and-islands)
"""
from __future__ import annotations

import argparse
import os
import re

from pyspark.sql import DataFrame, Window
from pyspark.sql import functions as F

from fleet import config
from fleet.lake import Lake, get_spark

LIMITS = {"engine_temp_c": (-40, 150), "speed_kmh": (0, 160), "fuel_pct": (0, 100)}
OVERHEAT_C, OVERHEAT_MIN_READINGS = 110, 3
SCHEMA = "device_id STRING, ts STRING, speed_kmh DOUBLE, engine_temp_c DOUBLE, fuel_pct DOUBLE, lat DOUBLE, lon DOUBLE"


def lake_for(env: config.Env, spark=None, secondary: bool = False) -> Lake:
    spark = spark or get_spark()
    catalog = env.dr_catalog if secondary else env.catalog
    root = env.dr_storage_root if secondary else env.storage_root
    return Lake(spark, root=None if catalog else root, catalog=catalog)


def _new_files(lake: Lake, landing: str) -> list[str]:
    done = set()
    if lake.exists("ops_ingested_files"):
        done = {r.file_name for r in lake.read("ops_ingested_files").collect()}
    names = sorted(n for n in os.listdir(landing) if n.endswith(".json")) if not re.match(r"^\w+://", landing) else \
        sorted(f.name for f in _dbutils_ls(landing))
    return [n for n in names if n not in done]


def _dbutils_ls(path: str):  # pragma: no cover - only on Databricks
    from pyspark.dbutils import DBUtils  # type: ignore
    from pyspark.sql import SparkSession
    return DBUtils(SparkSession.getActiveSession()).fs.ls(path)


def run(lake: Lake, landing: str) -> dict:
    files = _new_files(lake, landing)
    if not files:
        return {"files": 0}
    raw = (lake.spark.read.schema(SCHEMA).json([f"{landing.rstrip('/')}/{n}" for n in files])
           .withColumn("_source_file", F.regexp_extract(F.col("_metadata.file_path"), r"([^/]+)$", 1)))
    lake.write(raw, "bronze_telemetry", mode="append")
    t = raw.withColumn("ts", F.to_timestamp("ts"))
    reason = F.when(F.col("device_id").isNull(), "missing_device_id").when(F.col("ts").isNull(), "bad_timestamp")
    for c, (lo, hi) in LIMITS.items():
        reason = reason.when(~F.col(c).between(lo, hi), f"{c}_out_of_range")
    t = t.withColumn("reject_reason", reason).cache()
    lake.write(t.where("reject_reason IS NOT NULL"), "silver_quarantine", mode="append")
    good = t.where("reject_reason IS NULL").drop("reject_reason").dropDuplicates(["device_id", "ts"])
    if lake.exists("silver_telemetry"):
        new = good.join(lake.read("silver_telemetry").select("device_id", "ts"), ["device_id", "ts"], "left_anti").localCheckpoint()
        (lake.delta("silver_telemetry").alias("s").merge(good.alias("n"), "s.device_id = n.device_id AND s.ts = n.ts")
         .whenNotMatchedInsertAll().execute())
    else:
        new = good.localCheckpoint()
        lake.write(good, "silver_telemetry")
    dates = sorted({r.d for r in new.select(F.to_date("ts").alias("d")).distinct().collect()})
    out = {"files": len(files), "bronze": raw.count(), "quarantined": t.where("reject_reason IS NOT NULL").count(),
           "inserted": new.count(), "dates": [str(d) for d in dates]}
    t.unpersist()
    if dates:
        build_gold(lake, dates)
    lake.write(lake.spark.createDataFrame([(n,) for n in files], "file_name string"), "ops_ingested_files", mode="append")
    return out


def build_gold(lake: Lake, dates: list) -> None:
    s = lake.read("silver_telemetry")
    in_dates = F.to_date("ts").isin([str(d) for d in dates])
    hourly = (s.where(in_dates).groupBy("device_id", F.date_trunc("hour", "ts").alias("hour"))
              .agg(F.count("*").alias("readings"), F.round(F.avg("speed_kmh"), 1).alias("avg_speed_kmh"),
                   F.max("engine_temp_c").alias("max_engine_temp_c"), F.min("fuel_pct").alias("min_fuel_pct"),
                   F.round(F.sum(F.col("speed_kmh") * 5 / 60), 1).alias("km_driven"))
              .withColumn("date", F.to_date("hour")))
    where = "date IN (" + ", ".join(f"DATE'{d}'" for d in dates) + ")"
    lake.write(hourly, "gold_device_hourly", replace_where=where)

    # gaps and islands: consecutive hot readings share (row_number over all) - (row_number over hot ones)
    w_all = Window.partitionBy("device_id").orderBy("ts")
    w_hot = Window.partitionBy("device_id", "hot").orderBy("ts")
    events = (s.withColumn("hot", F.col("engine_temp_c") > OVERHEAT_C)
              .withColumn("island", F.row_number().over(w_all) - F.row_number().over(w_hot))
              .where("hot")
              .groupBy("device_id", "island")
              .agg(F.min("ts").alias("start_ts"), F.max("ts").alias("end_ts"), F.count("*").alias("readings"),
                   F.max("engine_temp_c").alias("max_temp_c"))
              .where(F.col("readings") >= OVERHEAT_MIN_READINGS).drop("island"))
    lake.write(events, "gold_overheat_events")


def main(argv=None) -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--env", default=None, help="config/<env>.yml (default: $FLEET_ENV or local)")
    a = ap.parse_args(argv)
    env = config.load(a.env)
    print(env.cloud, env.region, run(lake_for(env), env.landing))


if __name__ == "__main__":
    main()
