"""Questions an auditor asks, answered from the access log (locally) or system.access.audit (on Databricks)."""
from __future__ import annotations

from pyspark.sql import DataFrame, Window
from pyspark.sql import functions as F

from governance import policy as pol
from governance.lake import Lake

BUSINESS_HOURS = (7, 20)


def anomalies(lake: Lake, spike_factor: float = 5.0) -> DataFrame:
    """Off-hours reads of sensitive data, denied attempts, and days with far more reads than the user's usual."""
    log = lake.read("audit_access_log").withColumn("day", F.to_date("event_time"))
    off = (log.where((F.hour("event_time") < BUSINESS_HOURS[0]) | (F.hour("event_time") >= BUSINESS_HOURS[1]))
              .where("decision = 'allowed' AND table_name <> 'gold_claims_monthly'")
              .groupBy("user_name", "day").agg(F.count("*").alias("events")).withColumn("finding", F.lit("off_hours_access")))
    denied = (log.where("decision = 'denied'").groupBy("user_name", "day").agg(F.count("*").alias("events"))
                 .withColumn("finding", F.lit("access_denied")))
    daily = log.where("decision = 'allowed'").groupBy("user_name", "day").agg(F.count("*").alias("events"))
    w = Window.partitionBy("user_name").orderBy("day").rowsBetween(Window.unboundedPreceding, -1)
    spikes = (daily.withColumn("baseline", F.avg("events").over(w))
                   .where(F.col("baseline").isNotNull() & (F.col("events") > F.col("baseline") * spike_factor))
                   .select("user_name", "day", "events").withColumn("finding", F.lit("volume_spike")))
    return off.unionByName(denied).unionByName(spikes)


def access_review(lake: Lake, p: dict, as_of, unused_days: int = 90) -> list[dict]:
    """Every grant the policy creates, with its last use. Unused grants are candidates to revoke (least privilege)."""
    log = lake.read("audit_access_log").where("decision = 'allowed'")
    members = {}
    for u, spec in p["users"].items():
        for g in spec["groups"]:
            members.setdefault(g, set()).add(u)
    rows = []
    for table in p["tables"]:
        for g in pol.table_readers(p, table):
            used = log.where(F.col("table_name") == table).where(F.col("user_name").isin(list(members.get(g, [])) or ["-"]))
            last = used.agg(F.max("event_time")).first()[0]
            stale = last is None or (as_of - last.date()).days > unused_days
            rows.append({"table": table, "group": g, "last_used": last, "recommendation": "revoke" if stale else "keep"})
    return rows
