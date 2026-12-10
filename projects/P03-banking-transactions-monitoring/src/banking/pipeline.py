"""Banking transactions: validate, deduplicate, keep daily balances right when data is late,
raise rule-based alerts, and reconcile every balance against the core banking system.

Tables (local Delta folders or Unity Catalog):
  silver_accounts          account master + opening balance
  bronze_transactions      every row of every file, as strings, + source file
  silver_quarantine        rows that failed validation, with the reason
  silver_transactions      one row per txn_id, typed (MERGE insert-only: a re-sent txn is ignored)
  gold_daily_balances      closing balance per account per day (recomputed from the earliest date that changed)
  gold_alerts              one row per alert, never duplicated by a rerun; investigators own the status
  gold_recon               lake balance vs core balance per account per day
  ops_ingested_files       which files were loaded, by which run
  ops_runs                 one row per run with counts
"""
from __future__ import annotations

import argparse
import os
import re
import uuid
from datetime import date, datetime, timedelta, timezone

from pyspark.sql import DataFrame, Window
from pyspark.sql import functions as F

from banking.lake import Lake, get_spark

# Thresholds live in one place. In production they come from a rules table owned by the compliance team.
RULES = {
    "LARGE_CASH": {"min_amount": 10000},
    "STRUCTURING": {"low": 9000, "high": 10000, "count": 3, "window_hours": 24},
    "DORMANT_REACTIVATION": {"idle_days": 180, "min_amount": 2000},
    "RAPID_PASS_THROUGH": {"min_credit": 5000, "share": 0.9, "within_hours": 2},
}
DIRECTIONS = ("CR", "DR")
CURRENCY = "USD"


class ReconciliationError(Exception):
    """Raised when the pipeline's own numbers don't add up. A balance break is NOT this: that is a business finding."""


def _date_of(name: str) -> date:
    return date.fromisoformat(re.search(r"(\d{4}-\d{2}-\d{2})", name).group(1))


def _files(landing: str, sub: str, through: date | None) -> list[str]:
    folder = os.path.join(landing, sub)
    names = sorted(n for n in os.listdir(folder) if n.endswith(".csv"))
    return [os.path.join(folder, n) for n in names if through is None or _date_of(n) <= through]


def load_accounts(lake: Lake, landing: str) -> None:
    a = (lake.spark.read.option("header", True).csv(os.path.join(landing, "accounts", "accounts.csv"))
         .select("account_id", "customer_id", "account_type", F.to_date("opened_date").alias("opened_date"),
                 F.col("opening_balance").cast("decimal(18,2)").alias("opening_balance"),
                 F.to_date("balance_as_of").alias("balance_as_of"),
                 F.to_date("last_activity_date").alias("last_activity_date")))
    lake.write(a, "silver_accounts")


def new_files(lake: Lake, landing: str, through: date | None = None) -> list[str]:
    done = set()
    if lake.exists("ops_ingested_files"):
        done = {r.file_name for r in lake.read("ops_ingested_files").select("file_name").collect()}
    return [p for p in _files(landing, "transactions", through) if os.path.basename(p) not in done]


def ingest_bronze(lake: Lake, paths: list[str]) -> DataFrame:
    """All columns as strings, plus where each row came from. Replacing by source file makes a crashed run safe to repeat."""
    df = (lake.spark.read.option("header", True).option("inferSchema", False).csv(paths)
          .withColumn("_source_file", F.regexp_extract(F.input_file_name(), r"([^/]+)$", 1))
          .withColumn("_file_date", F.to_date(F.regexp_extract("_source_file", r"(\d{4}-\d{2}-\d{2})", 1))))
    names = ", ".join(f"'{os.path.basename(p)}'" for p in paths)
    lake.write(df, "bronze_transactions", replace_where=f"_source_file IN ({names})")
    return lake.read("bronze_transactions").where(f"_source_file IN ({names})")


def validate(lake: Lake, bronze: DataFrame) -> tuple[DataFrame, DataFrame]:
    """Typed rows + a reason for every row that can't be used. First failing check wins."""
    known = lake.read("silver_accounts").select("account_id", F.lit(True).alias("_known"))
    t = (bronze.select(
            F.trim("txn_id").alias("txn_id"), F.trim("account_id").alias("account_id"),
            F.expr("try_cast(txn_ts AS TIMESTAMP)").alias("txn_ts"),
            F.expr("try_cast(amount AS DECIMAL(18,2))").alias("amount"),
            F.upper(F.trim("direction")).alias("direction"), F.lower(F.trim("channel")).alias("channel"),
            F.upper(F.trim("currency")).alias("currency"), "_source_file", "_file_date",
            F.to_json(F.struct(*[F.col(c) for c in ["txn_id", "account_id", "txn_ts", "amount", "direction", "currency"]])).alias("raw"))
         .join(known, "account_id", "left"))
    reason = (F.when(F.col("txn_id").isNull() | (F.col("txn_id") == ""), "missing_txn_id")
              .when(F.col("amount").isNull(), "amount_not_numeric")
              .when(F.col("amount") <= 0, "amount_not_positive")
              .when(F.col("txn_ts").isNull(), "bad_timestamp")
              .when(~F.coalesce(F.col("direction").isin(*DIRECTIONS), F.lit(False)), "bad_direction")
              .when(F.coalesce(F.col("currency"), F.lit("")) != CURRENCY, "unsupported_currency")
              .when(F.col("_known").isNull(), "unknown_account"))
    t = t.withColumn("reject_reason", reason)
    bad = t.where("reject_reason IS NOT NULL").select("txn_id", "account_id", "raw", "reject_reason", "_source_file", "_file_date")
    good = (t.where("reject_reason IS NULL")
            .withColumn("txn_date", F.to_date("txn_ts"))
            .withColumn("signed_amount", F.when(F.col("direction") == "CR", F.col("amount")).otherwise(-F.col("amount")))
            .withColumn("late_days", F.datediff("_file_date", "txn_date"))
            .select("txn_id", "account_id", "txn_ts", "txn_date", "amount", "direction", "signed_amount", "channel",
                    "currency", "late_days", "_source_file", "_file_date"))
    return good, bad


def merge_silver(lake: Lake, good: DataFrame, run_id: str) -> dict:
    """Insert-only MERGE on txn_id: a transaction re-sent in any later file can never be counted twice."""
    batch = (good.withColumn("_rn", F.row_number().over(Window.partitionBy("txn_id").orderBy("_file_date", "_source_file")))
             .where("_rn = 1").drop("_rn").withColumn("_run_id", F.lit(run_id)))
    if lake.exists("silver_transactions"):
        fresh = batch.join(lake.read("silver_transactions").select("txn_id"), "txn_id", "left_anti")
    else:
        fresh = batch
    stats = fresh.agg(F.count("*").alias("n"), F.min("txn_date").alias("min_date"),
                      F.sum(F.when(F.col("late_days") > 0, 1).otherwise(0)).alias("late")).first()   # count BEFORE the merge
    if lake.exists("silver_transactions"):
        (lake.delta("silver_transactions").alias("s").merge(batch.alias("b"), "s.txn_id = b.txn_id")
         .whenNotMatchedInsertAll().execute())
    else:
        lake.write(batch, "silver_transactions")
    return {"inserted": stats.n, "late": stats.late or 0, "min_new_date": stats.min_date}


def build_balances(lake: Lake, through: date, changed_from: date | None) -> date:
    """Closing balance = opening + running sum of signed amounts. Only dates >= the earliest changed date are rewritten."""
    spark = lake.spark
    acc = lake.read("silver_accounts").select("account_id", "opening_balance", "balance_as_of")
    start = acc.agg(F.min("balance_as_of")).first()[0] + timedelta(days=1)
    prev_end = lake.read("gold_daily_balances").agg(F.max("balance_date")).first()[0] if lake.exists("gold_daily_balances") else None
    candidates = [d for d in (changed_from, prev_end + timedelta(days=1) if prev_end else start) if d is not None]
    rewrite_from = max(start, min(candidates))
    cal = spark.sql(f"SELECT explode(sequence(DATE'{start}', DATE'{through}', INTERVAL 1 DAY)) AS balance_date")
    net = (lake.read("silver_transactions").groupBy("account_id", F.col("txn_date").alias("balance_date"))
           .agg(F.sum("signed_amount").alias("net_amount"), F.count("*").alias("txn_count")))
    w = Window.partitionBy("account_id").orderBy("balance_date").rowsBetween(Window.unboundedPreceding, 0)
    bal = (acc.crossJoin(cal).join(net, ["account_id", "balance_date"], "left")
           .fillna({"net_amount": 0, "txn_count": 0})
           .withColumn("closing_balance", (F.col("opening_balance") + F.sum("net_amount").over(w)).cast("decimal(18,2)"))
           .where(F.col("balance_date") >= F.lit(rewrite_from))
           .select("account_id", "balance_date", F.col("net_amount").cast("decimal(18,2)").alias("net_amount"),
                   "txn_count", "closing_balance"))
    lake.write(bal, "gold_daily_balances", replace_where=f"balance_date >= DATE'{rewrite_from}'")
    return rewrite_from


def detect_alerts(lake: Lake) -> DataFrame:
    """Each rule returns the transaction that triggers it. Rules run over all of silver, so a late
    transaction still raises its alert, and the stable alert_id keeps reruns from duplicating."""
    tx = lake.read("silver_transactions")
    acc = lake.read("silver_accounts").select("account_id", "last_activity_date")
    r = RULES
    out = []

    lc = tx.where((F.col("channel") == "cash") & (F.col("amount") >= r["LARGE_CASH"]["min_amount"]))
    out.append(lc.select("account_id", "txn_id", "txn_ts", "amount", F.lit("LARGE_CASH").alias("rule_id"),
                         F.concat(F.lit("cash "), F.col("direction"), F.lit(" of "), F.col("amount").cast("string")).alias("details")))

    s = r["STRUCTURING"]
    dep = (tx.where((F.col("channel") == "cash") & (F.col("direction") == "CR") &
                    (F.col("amount") >= s["low"]) & (F.col("amount") < s["high"]))
           .withColumn("_sec", F.col("txn_ts").cast("long")))
    w = Window.partitionBy("account_id").orderBy("_sec").rangeBetween(-(s["window_hours"] * 3600 - 1), 0)
    st = (dep.withColumn("_n", F.count("*").over(w)).withColumn("_sum", F.sum("amount").over(w))
          .where(F.col("_n") >= s["count"]))
    out.append(st.select("account_id", "txn_id", "txn_ts", "amount", F.lit("STRUCTURING").alias("rule_id"),
                         F.format_string("%d cash deposits between %d and %d in %dh, total %s",
                                         F.col("_n"), F.lit(s["low"]), F.lit(s["high"]), F.lit(s["window_hours"]),
                                         F.col("_sum").cast("string")).alias("details")))

    d = r["DORMANT_REACTIVATION"]
    wl = Window.partitionBy("account_id").orderBy("txn_ts", "txn_id")
    dm = (tx.join(acc, "account_id")
          .withColumn("_prev", F.coalesce(F.to_date(F.lag("txn_ts").over(wl)), F.col("last_activity_date")))
          .withColumn("_idle", F.datediff("txn_date", "_prev"))
          .where((F.col("_idle") >= d["idle_days"]) & (F.col("direction") == "DR") & (F.col("amount") >= d["min_amount"])))
    out.append(dm.select("account_id", "txn_id", "txn_ts", "amount", F.lit("DORMANT_REACTIVATION").alias("rule_id"),
                         F.format_string("debit after %d idle days", F.col("_idle")).alias("details")))

    p = r["RAPID_PASS_THROUGH"]
    c = tx.where((F.col("direction") == "CR") & (F.col("amount") >= p["min_credit"])).select(
        "account_id", F.col("txn_id").alias("c_id"), F.col("txn_ts").alias("c_ts"), F.col("amount").alias("c_amt"))
    dbt = tx.where(F.col("direction") == "DR")
    pt = (dbt.join(c, "account_id")
          .where((F.col("txn_ts") > F.col("c_ts")) &
                 (F.col("txn_ts") <= F.col("c_ts") + F.expr(f"INTERVAL {p['within_hours']} HOURS")) &
                 (F.col("amount") >= F.col("c_amt") * p["share"]))
          .dropDuplicates(["txn_id"]))
    out.append(pt.select("account_id", "txn_id", "txn_ts", "amount", F.lit("RAPID_PASS_THROUGH").alias("rule_id"),
                         F.concat(F.lit("credit "), F.col("c_id"), F.lit(" of "), F.col("c_amt").cast("string"),
                                  F.lit(" moved out within "), F.lit(p["within_hours"]), F.lit("h")).alias("details")))

    allr = out[0]
    for o in out[1:]:
        allr = allr.unionByName(o)
    return allr.withColumn("alert_id", F.sha2(F.concat_ws("|", "rule_id", "account_id", "txn_id"), 256))


def merge_alerts(lake: Lake, alerts: DataFrame, run_id: str) -> int:
    """Insert new alerts only. Existing alerts keep the status an investigator gave them."""
    alerts = alerts.withColumn("status", F.lit("open")).withColumn("first_seen_run", F.lit(run_id)) \
                   .withColumn("raised_at", F.current_timestamp())
    if not lake.exists("gold_alerts"):
        n = alerts.count()
        lake.write(alerts, "gold_alerts")
        return n
    n = alerts.join(lake.read("gold_alerts").select("alert_id"), "alert_id", "left_anti").count()
    (lake.delta("gold_alerts").alias("g").merge(alerts.alias("a"), "g.alert_id = a.alert_id")
     .whenNotMatchedInsertAll().execute())
    return n


def reconcile_core(lake: Lake, landing: str, through: date) -> dict:
    """Compare every lake balance with the core banking balance for the same account and day."""
    core_paths = _files(landing, "core", through)
    core = (lake.spark.read.option("header", True).csv(core_paths)
            .select("account_id", F.to_date("balance_date").alias("balance_date"),
                    F.col("closing_balance").cast("decimal(18,2)").alias("core_balance")))
    lake.write(core, "bronze_core_balances")
    ours = lake.read("gold_daily_balances").select("account_id", "balance_date", F.col("closing_balance").alias("lake_balance"))
    rec = (core.join(ours, ["account_id", "balance_date"], "full")
           .where(F.col("balance_date") <= F.lit(through))
           .withColumn("difference", F.coalesce("lake_balance", F.lit(0)) - F.coalesce("core_balance", F.lit(0)))
           .withColumn("status", F.when(F.col("core_balance").isNull(), "missing_in_core")
                                  .when(F.col("lake_balance").isNull(), "missing_in_lake")
                                  .when(F.abs("difference") < 0.005, "matched").otherwise("break")))
    lake.write(rec, "gold_recon")
    counts = {r.status: r["count"] for r in lake.read("gold_recon").groupBy("status").count().collect()}
    return {"matched": counts.get("matched", 0), "breaks": sum(v for k, v in counts.items() if k != "matched")}


def run(lake: Lake, landing: str, through: date | None = None) -> dict:
    """One run: load every file not yet loaded (up to `through`), then rebuild what those files changed."""
    run_id = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S") + "-" + uuid.uuid4().hex[:6]
    load_accounts(lake, landing)
    paths = new_files(lake, landing, through)
    result = {"run_id": run_id, "files": [os.path.basename(p) for p in paths], "bronze": 0, "quarantined": 0,
              "inserted": 0, "duplicates": 0, "late": 0, "new_alerts": 0}
    if paths:
        bronze = ingest_bronze(lake, paths)
        good, bad = validate(lake, bronze)
        n_bronze, n_bad, n_good = bronze.count(), bad.count(), good.count()
        names = ", ".join(f"'{os.path.basename(p)}'" for p in paths)
        lake.write(bad.withColumn("_run_id", F.lit(run_id)), "silver_quarantine", replace_where=f"_source_file IN ({names})")
        m = merge_silver(lake, good, run_id)
        if n_bronze != n_bad + n_good:
            raise ReconciliationError(f"bronze {n_bronze} != quarantined {n_bad} + valid {n_good}")
        result.update(bronze=n_bronze, quarantined=n_bad, inserted=m["inserted"], late=m["late"],
                      duplicates=n_good - m["inserted"])
        loaded_to = max(_date_of(n) for n in set(result["files"]) | _ingested(lake))
        result["rewrite_from"] = str(build_balances(lake, loaded_to, m["min_new_date"]))
        result["new_alerts"] = merge_alerts(lake, detect_alerts(lake), run_id)
        log = lake.spark.createDataFrame([(os.path.basename(p), _date_of(p), run_id) for p in paths],
                                         "file_name string, file_date date, run_id string") \
                        .withColumn("ingested_at", F.current_timestamp())
        lake.write(log, "ops_ingested_files", mode="append")
    if not lake.exists("gold_daily_balances"):
        return result
    loaded_to = lake.read("gold_daily_balances").agg(F.max("balance_date")).first()[0]
    result.update(reconcile_core(lake, landing, loaded_to))
    check_integrity(lake)
    ops = lake.spark.createDataFrame([(run_id, len(paths), result["bronze"], result["quarantined"], result["inserted"],
                                       result["duplicates"], result["late"], result["new_alerts"], result["breaks"])],
                                     "run_id string, files int, bronze long, quarantined long, inserted long, duplicates long,"
                                     " late long, new_alerts long, recon_breaks long").withColumn("run_at", F.current_timestamp())
    lake.write(ops, "ops_runs", mode="append")
    return result


def _ingested(lake: Lake) -> set[str]:
    if not lake.exists("ops_ingested_files"):
        return set()
    return {r.file_name for r in lake.read("ops_ingested_files").select("file_name").collect()}


def check_integrity(lake: Lake) -> None:
    """Facts that must always be true. If one fails, the run fails before anyone reads a number."""
    tx = lake.read("silver_transactions")
    dup = tx.groupBy("txn_id").count().where("count > 1").count()
    if dup:
        raise ReconciliationError(f"{dup} txn_id values appear more than once in silver")
    bal = lake.read("gold_daily_balances")
    n_acc = lake.read("silver_accounts").count()
    days = bal.select("balance_date").distinct().count()
    if bal.count() != n_acc * days:
        raise ReconciliationError(f"balances {bal.count()} != accounts {n_acc} x days {days}")
    net_tx = tx.agg(F.sum("signed_amount")).first()[0] or 0
    net_bal = bal.agg(F.sum("net_amount")).first()[0] or 0
    if net_tx != net_bal:
        raise ReconciliationError(f"sum of transactions {net_tx} != sum of daily net movements {net_bal}")


def main(argv=None) -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--landing", default="landing")
    ap.add_argument("--root", default="lakehouse")
    ap.add_argument("--catalog", help="catalog.schema on Databricks (instead of --root)")
    ap.add_argument("--through", type=date.fromisoformat, help="only load files up to this date (replay day by day)")
    a = ap.parse_args(argv)
    lake = Lake(get_spark(), root=None if a.catalog else a.root, catalog=a.catalog)
    r = run(lake, a.landing, a.through)
    print({k: v for k, v in r.items() if k != "files"}, "files:", len(r["files"]))


if __name__ == "__main__":
    main()
