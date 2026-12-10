"""Delete what the policy says we may no longer keep, then VACUUM so it is really gone."""
from __future__ import annotations

from datetime import date, datetime, timezone

from pyspark.sql import functions as F

from governance.lake import Lake


def enforce(lake: Lake, p: dict, today: date, vacuum_hours: int = 168) -> list[dict]:
    log = []
    for table, spec in p["tables"].items():
        if not lake.exists(table):
            continue
        r = spec["retention"]
        cutoff = F.date_sub(F.lit(today), r["days"])
        before = lake.read(table).count()
        lake.delta(table).delete(F.col(r["column"]) < cutoff)
        deleted = before - lake.read(table).count()
        if deleted and vacuum_hours == 0:
            lake.spark.conf.set("spark.databricks.delta.retentionDurationCheck.enabled", "false")
        if deleted:
            lake.delta(table).vacuum(vacuum_hours)
        log.append((table, str(today), r["days"], deleted, datetime.now(timezone.utc).isoformat()))
    lake.write(lake.spark.createDataFrame(log, "table_name string, run_date string, retention_days int, rows_deleted long, run_at string"),
               "ops_retention_log", mode="append")
    return [dict(zip(["table", "run_date", "days", "deleted", "at"], x)) for x in log]
