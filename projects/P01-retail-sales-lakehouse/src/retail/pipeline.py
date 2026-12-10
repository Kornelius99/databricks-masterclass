"""Retail sales lakehouse: bronze -> silver (+ quarantine) -> gold, one day at a time.

Every step for a day overwrites only that day's slice (Delta replaceWhere), so re-running a day
never doubles the numbers. Each run ends with a reconciliation that raises if anything is lost.

  python -m retail.pipeline --landing landing --root lakehouse --all
  python -m retail.pipeline --landing landing --root lakehouse --date 2026-11-03
"""
from __future__ import annotations

import argparse
import glob
import os
import re
from datetime import date, datetime, timezone

from pyspark.sql import DataFrame, functions as F, Window

from retail.lake import Lake, get_spark

SALES_COLS = ["order_id", "store_id", "product_id", "qty", "price", "sold_at"]


class ReconciliationError(Exception):
    pass


# ---------- bronze: raw, as-is, plus where and when it came from ----------
def load_reference(lake: Lake, landing: str) -> None:
    s = lake.spark
    products = s.read.json(os.path.join(landing, "products.json"))
    stores = s.read.option("header", True).csv(os.path.join(landing, "stores.csv"))
    lake.write(products.withColumn("_loaded_at", F.current_timestamp()), "bronze_products")
    lake.write(stores.withColumn("_loaded_at", F.current_timestamp()), "bronze_stores")


def load_bronze_sales(lake: Lake, landing: str, day: date) -> int:
    path = os.path.join(landing, "sales", f"sales_{day:%Y%m%d}.csv")
    raw = (lake.spark.read.option("header", True).schema(", ".join(f"{c} STRING" for c in SALES_COLS)).csv(path)
           .withColumn("_source_file", F.lit(os.path.basename(path)))
           .withColumn("_file_date", F.lit(day.isoformat()).cast("date"))
           .withColumn("_loaded_at", F.current_timestamp()))
    lake.write(raw, "bronze_sales", replace_where=f"_file_date = '{day}'", partition_by="_file_date")
    return lake.read("bronze_sales").where(F.col("_file_date") == F.lit(day.isoformat())).count()


# ---------- silver: typed, deduplicated, validated; bad rows go to quarantine with a reason ----------
def build_silver(lake: Lake, day: date) -> dict:
    bronze = lake.read("bronze_sales").where(F.col("_file_date") == F.lit(day.isoformat()))
    products = lake.read("bronze_products").select("product_id", "category")
    stores = lake.read("bronze_stores").select("store_id")

    deduped = bronze.dropDuplicates(SALES_COLS)                       # exact re-sent rows
    typed = (deduped
             .withColumn("qty_i", F.expr("try_cast(qty AS INT)"))
             .withColumn("price_d", F.expr("try_cast(price AS DECIMAL(10,2))"))
             .withColumn("sold_ts", F.expr("try_cast(sold_at AS TIMESTAMP)"))
             .join(products.withColumnRenamed("product_id", "p_id"), F.col("product_id") == F.col("p_id"), "left")
             .join(stores.withColumnRenamed("store_id", "s_id"), F.col("store_id") == F.col("s_id"), "left")
             .withColumn("order_id_count", F.count("*").over(Window.partitionBy("order_id"))))

    reason = (F.when(F.col("qty_i").isNull() | (F.col("qty_i") <= 0), "qty_not_positive")
               .when(F.col("price_d").isNull(), "price_not_numeric")
               .when(F.col("price_d") < 0, "price_negative")
               .when(F.col("p_id").isNull(), "unknown_product")
               .when(F.col("s_id").isNull(), "unknown_store")
               .when(F.col("sold_ts").isNull(), "bad_timestamp")
               .when(F.to_date("sold_ts") != F.col("_file_date"), "sale_date_mismatch")
               .when(F.col("order_id_count") > 1, "conflicting_order_id"))
    checked = typed.withColumn("reject_reason", reason).cache()

    good = (checked.where(F.col("reject_reason").isNull())
            .select("order_id", "store_id", "product_id", "category",
                    F.col("qty_i").alias("qty"), F.col("price_d").alias("price"),
                    (F.col("qty_i") * F.col("price_d")).cast("decimal(12,2)").alias("revenue"),
                    F.col("sold_ts").alias("sold_at"), F.col("_file_date").alias("sale_date"),
                    "_source_file"))
    bad = (checked.where(F.col("reject_reason").isNotNull())
           .select(*SALES_COLS, "reject_reason", "_source_file", "_file_date",
                   F.current_timestamp().alias("_quarantined_at")))

    lake.write(good, "silver_sales", replace_where=f"sale_date = '{day}'", partition_by="sale_date")
    lake.write(bad, "quarantine_sales", replace_where=f"_file_date = '{day}'", partition_by="_file_date")
    stats = {"bronze_rows": bronze.count(), "duplicates_removed": bronze.count() - deduped.count(),
             "quarantined": bad.count(), "silver_rows": good.count()}
    checked.unpersist()
    return stats


# ---------- gold: what the managers asked for ----------
def build_gold(lake: Lake, day: date) -> None:
    silver = lake.read("silver_sales").where(F.col("sale_date") == F.lit(day.isoformat()))
    stores = lake.read("bronze_stores").select("store_id", "store_name", "country")
    gold = (silver.join(stores, "store_id")
            .groupBy("sale_date", "store_id", "store_name", "country", "category")
            .agg(F.countDistinct("order_id").alias("orders"), F.sum("qty").alias("units"),
                 F.sum("revenue").cast("decimal(14,2)").alias("revenue")))
    lake.write(gold, "gold_daily_sales", replace_where=f"sale_date = '{day}'", partition_by="sale_date")


# ---------- reconciliation: the run fails loudly if a single row or penny is lost ----------
def reconcile(lake: Lake, day: date, stats: dict) -> dict:
    d = F.lit(day.isoformat())
    silver_rev = lake.read("silver_sales").where(F.col("sale_date") == d).agg(F.sum("revenue")).first()[0]
    gold_rev = lake.read("gold_daily_sales").where(F.col("sale_date") == d).agg(F.sum("revenue")).first()[0]
    result = {**stats, "sale_date": day.isoformat(), "silver_revenue": silver_rev, "gold_revenue": gold_rev,
              "run_at": datetime.now(timezone.utc).replace(tzinfo=None)}
    if stats["bronze_rows"] != stats["duplicates_removed"] + stats["quarantined"] + stats["silver_rows"]:
        raise ReconciliationError(f"{day}: rows lost between bronze and silver: {stats}")
    if silver_rev != gold_rev:
        raise ReconciliationError(f"{day}: gold revenue {gold_rev} != silver revenue {silver_rev}")
    log = lake.spark.createDataFrame([result]).withColumn("sale_date", F.col("sale_date").cast("date"))
    lake.write(log, "ops_run_log", replace_where=f"sale_date = '{day}'")
    return result


def run_day(lake: Lake, landing: str, day: date) -> dict:
    load_bronze_sales(lake, landing, day)
    stats = build_silver(lake, day)
    build_gold(lake, day)
    return reconcile(lake, day, stats)


def available_days(landing: str) -> list[date]:
    files = sorted(glob.glob(os.path.join(landing, "sales", "sales_*.csv")))
    return [datetime.strptime(re.search(r"(\d{8})", f).group(1), "%Y%m%d").date() for f in files]


def main(argv=None) -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--landing", default="landing")
    ap.add_argument("--root", default="lakehouse", help="local folder for Delta tables")
    ap.add_argument("--catalog", help="catalog.schema on Databricks (instead of --root)")
    ap.add_argument("--date", help="YYYY-MM-DD; default: every file in landing/sales")
    ap.add_argument("--all", action="store_true")
    a = ap.parse_args(argv)
    lake = Lake(get_spark(), root=None if a.catalog else a.root, catalog=a.catalog)
    load_reference(lake, a.landing)
    days = [date.fromisoformat(a.date)] if a.date else available_days(a.landing)
    for d in days:
        r = run_day(lake, a.landing, d)
        print(f"{r['sale_date']}  bronze {r['bronze_rows']:>5}  dupes {r['duplicates_removed']:>3}  "
              f"quarantined {r['quarantined']:>3}  silver {r['silver_rows']:>5}  revenue {r['gold_revenue']}  OK")


if __name__ == "__main__":
    main()
