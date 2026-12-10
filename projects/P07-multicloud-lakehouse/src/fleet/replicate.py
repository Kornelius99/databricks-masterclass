"""Disaster recovery: keep a copy of every table in a second region, incrementally, and prove it matches.

How: Change Data Feed. For each table, read the changes since the last version we replicated, keep the newest change per key,
and MERGE them into the secondary (deletes included). Works on any cloud and with open-source Delta.
On Databricks you can use `CREATE OR REPLACE TABLE dr.t DEEP CLONE prod.t` (also incremental) or Delta Sharing instead.
"""
from __future__ import annotations

import argparse
from datetime import datetime, timezone

from pyspark.sql import Window
from pyspark.sql import functions as F

from fleet import config
from fleet.lake import Lake
from fleet.pipeline import lake_for

TABLES = {   # table -> business key
    "silver_telemetry": ["device_id", "ts"],
    "gold_device_hourly": ["device_id", "hour"],
    "gold_overheat_events": ["device_id", "start_ts"],
    "ops_ingested_files": ["file_name"],
}
STATE = "ops_replication_state"


def _last_version(dst: Lake, table: str) -> int | None:
    if not dst.exists(STATE):
        return None
    r = dst.read(STATE).where(F.col("table_name") == table).agg(F.max("source_version")).first()[0]
    return r


def replicate_table(src: Lake, dst: Lake, table: str) -> dict:
    keys = TABLES[table]
    head = src.delta(table).history(1).first().version
    last = _last_version(dst, table)
    if last is None or not dst.exists(table):
        df = src.read(table)
        dst.write(df, table)
        copied = df.count()
    elif last >= head:
        return {"table": table, "from": last, "to": head, "changes": 0}
    else:
        ch = (src.spark.read.format("delta").option("readChangeFeed", "true").option("startingVersion", last + 1)
              .option("endingVersion", head))
        ch = ch.table(src._table(table)) if src.catalog else ch.load(src._path(table))
        ch = ch.where("_change_type != 'update_preimage'")
        prio = F.when(F.col("_change_type") == "delete", 0).otherwise(1)     # within one version: delete then insert
        w = Window.partitionBy(*keys).orderBy(F.col("_commit_version").desc(), prio.desc())
        latest = ch.withColumn("_rn", F.row_number().over(w)).where("_rn = 1").drop("_rn")
        cols = [c for c in src.read(table).columns]
        cond = " AND ".join(f"t.`{k}` = s.`{k}`" for k in keys)
        (dst.delta(table).alias("t").merge(latest.alias("s"), cond)
         .whenMatchedDelete(condition="s._change_type = 'delete'")
         .whenMatchedUpdate(condition="s._change_type != 'delete'", set={c: f"s.`{c}`" for c in cols})
         .whenNotMatchedInsert(condition="s._change_type != 'delete'", values={c: f"s.`{c}`" for c in cols})
         .execute())
        copied = latest.count()
    state = dst.spark.createDataFrame([(table, int(head), datetime.now(timezone.utc).isoformat())],
                                      "table_name string, source_version long, replicated_at string")
    dst.write(state, STATE, mode="append")
    return {"table": table, "from": last, "to": head, "changes": copied}


def verify(src: Lake, dst: Lake) -> dict:
    """Same rows, same content: count + an order-independent checksum of every row."""
    out = {}
    for t in TABLES:
        def digest(lake):
            df = lake.read(t)
            row = df.select(F.count("*").alias("n"),
                            F.sum(F.conv(F.substring(F.sha2(F.to_json(F.struct(*sorted(df.columns))), 256), 1, 15), 16, 10)
                                  .cast("decimal(38,0)")).alias("h")).first()
            return (row.n, row.h)
        out[t] = digest(src) == digest(dst)
    return out


def replicate_all(src: Lake, dst: Lake) -> list[dict]:
    return [replicate_table(src, dst, t) for t in TABLES if src.exists(t)]


def main(argv=None) -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--env", default=None)
    a = ap.parse_args(argv)
    env = config.load(a.env)
    src, dst = lake_for(env), lake_for(env, secondary=True)
    for r in replicate_all(src, dst):
        print(r)
    v = verify(src, dst)
    print(v)
    if not all(v.values()):
        raise SystemExit("DR copy does not match primary")


if __name__ == "__main__":
    main()
