"""Telecom sales commission platform.

  1. Incremental ingest: only files not yet in ops_ingested_files are loaded (safe to rerun any time).
  2. dim_agent as SCD Type 2: every team change becomes a new version with valid_from / valid_to.
  3. silver_orders: latest version of every order (MERGE, newer updated_at wins).
  4. Commission from a rules TABLE (product, team, dates, priority): no rates in code.
     Each completed order is paid using the agent's team ON THE ORDER DATE.
  5. Reconciliation: completed sales = commissioned + unassigned, and no order is paid twice.

  python -m commission.pipeline --landing landing --root lakehouse
"""
from __future__ import annotations

import argparse
import glob
import os
import re
from datetime import date, datetime, timezone

from pyspark.sql import DataFrame, functions as F, Window

from commission.lake import Lake, get_spark

ORDER_COLS = ["order_id", "agent_id", "product", "plan_value", "order_date", "status", "updated_at"]
TRACKED = ["agent_name", "team", "region"]          # a change in any of these creates a new agent version
OPEN_END = "9999-12-31"


class ReconciliationError(Exception):
    pass


def file_date(path: str) -> date:
    return datetime.strptime(re.search(r"(\d{8})", path).group(1), "%Y%m%d").date()


# ---------------- 1. incremental ingest ----------------
def already_ingested(lake: Lake) -> set[str]:
    if not lake.exists("ops_ingested_files"):
        return set()
    return {r.file_name for r in lake.read("ops_ingested_files").select("file_name").collect()}


def log_ingest(lake: Lake, file_name: str, kind: str, rows: int) -> None:
    df = lake.spark.createDataFrame([(file_name, kind, rows, datetime.now(timezone.utc).replace(tzinfo=None))],
                                    "file_name string, kind string, rows long, ingested_at timestamp")
    lake.write(df, "ops_ingested_files", mode="append")


def new_files(lake: Lake, landing: str) -> list[tuple[date, str, str]]:
    done = already_ingested(lake)
    found = [(file_date(p), "agents", p) for p in glob.glob(os.path.join(landing, "agents", "*.csv"))]
    found += [(file_date(p), "orders", p) for p in glob.glob(os.path.join(landing, "orders", "*.csv"))]
    # agents before orders on the same date, so a new agent exists before their first order
    return sorted([f for f in found if os.path.basename(f[2]) not in done], key=lambda x: (x[0], x[1]))


# ---------------- 2. SCD Type 2 agents ----------------
def apply_agent_snapshot(lake: Lake, path: str) -> dict:
    snap_date = file_date(path)
    snap = (lake.spark.read.option("header", True).csv(path)
            .withColumn("attr_hash", F.sha2(F.concat_ws("||", *TRACKED), 256)))
    if not lake.exists("dim_agent"):
        first = snap.select("agent_id", *TRACKED, "attr_hash",
                            F.lit(snap_date).cast("date").alias("valid_from"),
                            F.lit(OPEN_END).cast("date").alias("valid_to"), F.lit(True).alias("is_current"))
        lake.write(first, "dim_agent")
        return {"new": first.count(), "changed": 0}

    current = lake.read("dim_agent").where("is_current")
    changed = (snap.alias("s").join(current.alias("c"), "agent_id")
               .where(F.col("s.attr_hash") != F.col("c.attr_hash")).select("s.*"))
    brand_new = snap.join(current, "agent_id", "left_anti")
    counts = {"new": brand_new.count(), "changed": changed.count()}     # count BEFORE the merge changes "current"
    # one MERGE: rows with a merge_key close the old version; rows with a null key insert the new version
    staged = (changed.withColumn("merge_key", F.col("agent_id"))
              .unionByName(changed.unionByName(brand_new).withColumn("merge_key", F.lit(None).cast("string"))))
    d = F.lit(snap_date).cast("date")
    (lake.delta("dim_agent").alias("t")
     .merge(staged.alias("s"), "t.agent_id = s.merge_key AND t.is_current")
     .whenMatchedUpdate(set={"is_current": F.lit(False), "valid_to": d})
     .whenNotMatchedInsert(values={**{c: f"s.{c}" for c in ["agent_id", *TRACKED, "attr_hash"]},
                                   "valid_from": d, "valid_to": F.lit(OPEN_END).cast("date"), "is_current": F.lit(True)})
     .execute())
    return counts


# ---------------- 3. orders: latest version wins ----------------
def apply_order_batch(lake: Lake, path: str) -> dict:
    raw = (lake.spark.read.option("header", True).schema(", ".join(f"{c} STRING" for c in ORDER_COLS)).csv(path)
           .withColumn("_source_file", F.lit(os.path.basename(path))))
    lake.write(raw.withColumn("_ingested_at", F.current_timestamp()), "bronze_orders", mode="append")
    typed = (raw.select("order_id", "agent_id", "product",
                        F.col("plan_value").cast("decimal(10,2)").alias("plan_value"),
                        F.col("order_date").cast("date").alias("order_date"), "status",
                        F.col("updated_at").cast("timestamp").alias("updated_at"), "_source_file"))
    latest = (typed.withColumn("rn", F.row_number().over(Window.partitionBy("order_id").orderBy(F.desc("updated_at"))))
              .where("rn = 1").drop("rn"))
    if not lake.exists("silver_orders"):
        lake.write(latest, "silver_orders")
    else:
        (lake.delta("silver_orders").alias("t").merge(latest.alias("s"), "t.order_id = s.order_id")
         .whenMatchedUpdateAll(condition="s.updated_at > t.updated_at")
         .whenNotMatchedInsertAll().execute())
    return {"raw_rows": raw.count(), "orders": latest.count()}


# ---------------- 4. commission from the rules table ----------------
def build_commission(lake: Lake, landing: str) -> dict:
    s = lake.spark
    rules = (s.read.option("header", True).csv(os.path.join(landing, "commission_rules.csv"))
             .select("rule_id", F.col("product").alias("r_product"), F.col("team").alias("r_team"),
                     F.col("valid_from").cast("date").alias("r_from"), F.col("valid_to").cast("date").alias("r_to"),
                     F.col("rate_pct").cast("decimal(6,3)").alias("rate_pct"),
                     F.col("flat_amount").cast("decimal(10,2)").alias("flat_amount"),
                     F.col("priority").cast("int").alias("priority"), "campaign"))
    lake.write(rules, "ref_commission_rules")
    completed = lake.read("silver_orders").where("status = 'completed'")
    agents = lake.read("dim_agent")

    with_team = (completed.alias("o").join(
        agents.alias("a"),
        (F.col("o.agent_id") == F.col("a.agent_id")) & (F.col("o.order_date") >= F.col("a.valid_from"))
        & (F.col("o.order_date") < F.col("a.valid_to")), "left")
        .select("o.*", F.col("a.agent_name"), F.col("a.team").alias("team_at_sale")))

    matched = with_team.join(
        rules, (F.col("product") == F.col("r_product")) & F.col("r_team").isin(F.col("team_at_sale"), F.lit("*"))
        & F.col("order_date").between(F.col("r_from"), F.col("r_to")), "left")
    w = Window.partitionBy("order_id")
    ranked = (matched.withColumn("top", F.max("priority").over(w))
              .where(F.col("priority").isNull() | (F.col("priority") == F.col("top")))
              .withColumn("n_top", F.count("rule_id").over(w)))

    reason = (F.when(F.col("team_at_sale").isNull(), "unknown_agent")
               .when(F.col("rule_id").isNull(), "no_matching_rule")
               .when(F.col("n_top") > 1, "ambiguous_rule"))
    scored = ranked.withColumn("unassigned_reason", reason).cache()

    fact = (scored.where(F.col("unassigned_reason").isNull())
            .select("order_id", "agent_id", "agent_name", "team_at_sale", "product", "order_date", "plan_value",
                    "rule_id", "campaign",
                    F.coalesce(F.col("flat_amount"), F.round(F.col("plan_value") * F.col("rate_pct") / 100, 2))
                    .cast("decimal(10,2)").alias("commission")))
    unassigned = (scored.where(F.col("unassigned_reason").isNotNull())
                  .dropDuplicates(["order_id"])
                  .select("order_id", "agent_id", "product", "order_date", "plan_value", "unassigned_reason"))
    lake.write(fact, "fact_commission")
    lake.write(unassigned, "gold_unassigned_orders")
    monthly = (fact.groupBy(F.date_format("order_date", "yyyy-MM").alias("month"), "agent_id", "agent_name", "team_at_sale")
               .agg(F.count("*").alias("orders"), F.sum("plan_value").alias("sales_value"),
                    F.sum("commission").alias("commission")))
    lake.write(monthly, "gold_commission_monthly")
    scored.unpersist()
    return reconcile(lake)


# ---------------- 5. reconciliation ----------------
def reconcile(lake: Lake) -> dict:
    completed = lake.read("silver_orders").where("status = 'completed'").agg(F.count("*"), F.sum("plan_value")).first()
    fact = lake.read("fact_commission")
    paid = fact.agg(F.count("*"), F.countDistinct("order_id"), F.sum("plan_value"), F.sum("commission")).first()
    un = lake.read("gold_unassigned_orders").agg(F.count("*"), F.sum("plan_value")).first()
    r = {"completed_orders": completed[0], "completed_value": completed[1] or 0,
         "paid_orders": paid[0], "paid_value": paid[2] or 0, "commission": paid[3] or 0,
         "unassigned_orders": un[0], "unassigned_value": un[1] or 0}
    if paid[0] != paid[1]:
        raise ReconciliationError("an order is paid more than once")
    if r["completed_orders"] != r["paid_orders"] + r["unassigned_orders"] or \
            r["completed_value"] != r["paid_value"] + r["unassigned_value"]:
        raise ReconciliationError(f"completed sales != paid + unassigned: {r}")
    return r


def run(lake: Lake, landing: str) -> dict:
    loaded = []
    for d, kind, path in new_files(lake, landing):
        stats = apply_agent_snapshot(lake, path) if kind == "agents" else apply_order_batch(lake, path)
        log_ingest(lake, os.path.basename(path), kind, stats.get("raw_rows", stats.get("new", 0)))
        loaded.append((d.isoformat(), kind, stats))
    result = build_commission(lake, landing)
    return {"loaded": loaded, **result}


def main(argv=None) -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--landing", default="landing")
    ap.add_argument("--root", default="lakehouse")
    ap.add_argument("--catalog", help="catalog.schema on Databricks (instead of --root)")
    a = ap.parse_args(argv)
    lake = Lake(get_spark(), root=None if a.catalog else a.root, catalog=a.catalog)
    r = run(lake, a.landing)
    for d, kind, stats in r["loaded"]:
        print(f"loaded {kind:6} {d}  {stats}")
    print({k: v for k, v in r.items() if k != "loaded"}, "RECONCILED")


if __name__ == "__main__":
    main()
