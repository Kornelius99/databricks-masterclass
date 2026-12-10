"""Move a legacy warehouse to Delta: full load first, then incremental loads during the parallel run.

  extract   JDBC: partitioned reads for big tables, `last_modified > watermark` for incremental, key-only reads to find hard deletes
  translate fix the legacy habits once, in one place (padded CHAR keys, text dates, cents, status codes, '' vs NULL)
  load      full = overwrite; incremental = MERGE on the business key; hard deletes in legacy = soft deletes here
  gold      the legacy report view, rewritten in Spark SQL, so the recon can prove they agree
"""
from __future__ import annotations

import argparse
import uuid
from datetime import datetime, timezone

from pyspark.sql import DataFrame
from pyspark.sql import functions as F

from migration.lake import Lake, get_spark

DRIVER = "org.sqlite.JDBC"
STATUS = {"C": "completed", "X": "cancelled", "P": "pending"}
TABLES = {   # load order matters: parents before children
    "products":    {"source": "dbo_products", "keys": ["product_id"], "watermark": None},          # small: full reload every run
    "customers":   {"source": "dbo_customers", "keys": ["customer_id"], "watermark": "last_modified", "deletes": True},
    "orders":      {"source": "dbo_orders", "keys": ["order_id"], "watermark": "last_modified", "deletes": True,
                    "partition_column": "order_id"},
    "order_lines": {"source": "dbo_order_lines", "keys": ["order_id", "line_no"], "parent": "orders",
                    "partition_column": "order_id"},
}


# ------------------------------------------------------------------ extract
def jdbc(spark, url: str, query: str, partition_column: str | None = None, partitions: int = 4,
         schema: str | None = None) -> DataFrame:
    """schema: Spark types for the result ("a STRING, b DOUBLE"). Drivers often report computed columns badly;
    customSchema stops Spark guessing."""
    r = spark.read.format("jdbc").option("url", url).option("driver", DRIVER).option("fetchsize", 10000)
    if schema:
        r = r.option("customSchema", schema)
    if partition_column:
        b = (spark.read.format("jdbc").option("url", url).option("driver", DRIVER).option("customSchema", "lo LONG, hi LONG")
             .option("query", f"SELECT MIN({partition_column}) AS lo, MAX({partition_column}) AS hi FROM ({query}) q").load().first())
        if b.lo is not None:
            # Spark issues one query per range: WHERE order_id >= x AND order_id < y, in parallel
            return (r.option("dbtable", f"({query}) t").option("partitionColumn", partition_column)
                    .option("lowerBound", int(b.lo)).option("upperBound", int(b.hi) + 1).option("numPartitions", partitions).load())
    return r.option("query", query).load()


def _watermark(lake: Lake, table: str) -> str | None:
    if not lake.exists("ops_watermarks"):
        return None
    row = lake.read("ops_watermarks").where(F.col("table_name") == table).orderBy(F.col("updated_at").desc()).first()
    return row.high_water_mark if row else None


def extract(lake: Lake, url: str, name: str, full: bool, changed_orders: str | None = None) -> DataFrame:
    spec = TABLES[name]
    hwm = _watermark(lake, name) if spec.get("watermark") and not full else None
    if spec.get("parent") and changed_orders is not None:
        # children have no last_modified: take every line of every order that changed
        q = f"SELECT l.* FROM {spec['source']} l WHERE l.order_id IN ({changed_orders})"
    elif hwm:
        q = f"SELECT * FROM {spec['source']} WHERE {spec['watermark']} > '{hwm}'"
    else:
        q = f"SELECT * FROM {spec['source']}"
    return jdbc(lake.spark, url, q, spec.get("partition_column"))


# ------------------------------------------------------------------ translate (every legacy habit is fixed here and only here)
def translate(name: str, df: DataFrame) -> DataFrame:
    if name == "customers":
        return df.select(F.trim("customer_id").alias("customer_id"), "full_name",
                         F.lower(F.nullif(F.trim("email"), F.lit(""))).alias("email"), "country",
                         F.to_timestamp("created_at").alias("created_at"),
                         F.to_timestamp("last_modified").alias("source_modified_at"))
    if name == "products":
        return df.select(F.col("product_id").cast("int"), "product_name", "category",
                         F.round("list_price", 2).cast("decimal(10,2)").alias("list_price"))
    if name == "orders":
        return df.select(F.col("order_id").cast("long"), F.trim("customer_id").alias("customer_id"),
                         F.to_date("order_date", "dd/MM/yyyy").alias("order_date"),
                         F.coalesce(F.create_map(*[F.lit(x) for kv in STATUS.items() for x in kv])[F.col("status")],
                                    F.lit("unknown")).alias("status"),
                         "channel", F.to_timestamp("last_modified").alias("source_modified_at"))
    if name == "order_lines":
        price = (F.col("unit_price_cents").cast("decimal(14,0)") / 100).cast("decimal(12,2)")
        disc = F.coalesce(F.col("discount_pct"), F.lit(0)).cast("decimal(5,2)")
        return df.select(F.col("order_id").cast("long"), F.col("line_no").cast("int"), F.col("product_id").cast("int"),
                         F.col("qty").cast("int"), price.alias("unit_price"), disc.alias("discount_pct"),
                         F.round(F.col("qty") * price * (1 - disc / 100), 2).cast("decimal(14,2)").alias("net_amount"))
    raise ValueError(name)


# ------------------------------------------------------------------ load
def _audit(df: DataFrame, run_id: str) -> DataFrame:
    return (df.withColumn("is_deleted", F.lit(False)).withColumn("deleted_at", F.lit(None).cast("timestamp"))
              .withColumn("_run_id", F.lit(run_id)).withColumn("_loaded_at", F.current_timestamp()))


def load(lake: Lake, name: str, df: DataFrame, run_id: str, full: bool, scope_orders: str | None = None) -> None:
    target = f"silver_{name}"
    df = _audit(df, run_id)
    if full or not lake.exists(target):
        lake.write(df, target)
        return
    keys = TABLES[name]["keys"]
    cond = " AND ".join(f"t.{k} = s.{k}" for k in keys)
    m = (lake.delta(target).alias("t").merge(df.alias("s"), cond)
         .whenMatchedUpdateAll().whenNotMatchedInsertAll())
    if scope_orders:
        # a line removed in legacy: the order was re-sent without it -> soft delete, but ONLY inside the orders we re-read
        m = m.whenNotMatchedBySourceUpdate(condition=f"t.order_id IN ({scope_orders}) AND NOT t.is_deleted",
                                           set={"is_deleted": "true", "deleted_at": "current_timestamp()", "_run_id": f"'{run_id}'"})
    m.execute()


def soft_delete_missing(lake: Lake, url: str, name: str, run_id: str) -> list:
    """Legacy purge jobs delete rows without a trace. A key-only read finds them; we keep them, flagged."""
    spec = TABLES[name]
    keys = spec["keys"]
    src = jdbc(lake.spark, url, f"SELECT {', '.join(keys)} FROM {spec['source']}")
    if name == "customers":
        src = src.select(F.trim("customer_id").alias("customer_id"))
    tgt = lake.read(f"silver_{name}").where("NOT is_deleted").select(*keys)
    gone = tgt.join(src, keys, "left_anti").collect()
    if gone:
        k = keys[0]
        ids = ", ".join(repr(r[k]) if isinstance(r[k], str) else str(r[k]) for r in gone)
        lake.delta(f"silver_{name}").update(F.expr(f"{k} IN ({ids})"),
                                            {"is_deleted": F.lit(True), "deleted_at": F.current_timestamp(), "_run_id": F.lit(run_id)})
    return [r[0] for r in gone]


def _save_watermark(lake: Lake, name: str, df_raw: DataFrame, run_id: str) -> str | None:
    """High-water mark = the newest last_modified we actually read, never 'now': clocks differ and transactions commit late."""
    hwm = df_raw.agg(F.max(TABLES[name]["watermark"])).first()[0]
    if hwm is None:
        return _watermark(lake, name)
    row = lake.spark.createDataFrame([(name, str(hwm), run_id)], "table_name string, high_water_mark string, run_id string") \
                    .withColumn("updated_at", F.current_timestamp())
    lake.write(row, "ops_watermarks", mode="append")
    return str(hwm)


def build_gold(lake: Lake) -> None:
    """The legacy vw_monthly_revenue, rewritten. Same business rule: completed orders, customer's current country."""
    o = lake.read("silver_orders").where("NOT is_deleted AND status = 'completed'")
    line = lake.read("silver_order_lines").where("NOT is_deleted")
    c = lake.read("silver_customers").where("NOT is_deleted").select("customer_id", "country")
    g = (o.join(line, "order_id").join(c, "customer_id")
         .groupBy(F.date_format("order_date", "yyyy-MM").alias("month"), "country")
         .agg(F.countDistinct("order_id").alias("orders"),
              # the legacy rule: add up the UNROUNDED line amounts, round once at the end (not the sum of rounded lines)
              F.round(F.sum(F.col("qty") * F.col("unit_price") * (1 - F.col("discount_pct") / 100)), 2)
               .cast("decimal(16,2)").alias("revenue")))
    lake.write(g, "gold_monthly_revenue")


def run(lake: Lake, url: str, full: bool | None = None) -> dict:
    run_id = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S") + "-" + uuid.uuid4().hex[:6]
    if full is None:
        full = _watermark(lake, "orders") is None
    out = {"run_id": run_id, "mode": "full" if full else "incremental", "extracted": {}, "partitions": {}, "soft_deleted": {}}
    changed_orders = None
    for name, spec in TABLES.items():
        if spec.get("parent") and not full:
            if not changed_orders:
                out["extracted"][name] = 0
                continue
            raw = extract(lake, url, name, full, changed_orders)
        else:
            raw = extract(lake, url, name, full)
        raw = raw.cache()
        out["extracted"][name] = raw.count()
        out["partitions"][name] = raw.rdd.getNumPartitions()
        if name == "orders" and not full:
            ids = [r.order_id for r in raw.select("order_id").collect()]
            changed_orders = ", ".join(str(i) for i in ids) or None
        reload_all = full or (spec.get("watermark") is None and not spec.get("parent"))
        load(lake, name, translate(name, raw), run_id, reload_all,
             scope_orders=changed_orders if spec.get("parent") and not full else None)
        if spec.get("watermark"):
            out.setdefault("watermarks", {})[name] = _save_watermark(lake, name, raw, run_id)
        if spec.get("deletes") and not full:
            out["soft_deleted"][name] = soft_delete_missing(lake, url, name, run_id)
            if name == "orders" and out["soft_deleted"][name]:
                # a purged order takes its lines with it, or the line totals stay too high
                ids = ", ".join(str(i) for i in out["soft_deleted"][name])
                lake.delta("silver_order_lines").update(F.expr(f"order_id IN ({ids}) AND NOT is_deleted"),
                                                        {"is_deleted": F.lit(True), "deleted_at": F.current_timestamp(),
                                                         "_run_id": F.lit(run_id)})
        raw.unpersist()
    build_gold(lake)
    return out


def main(argv=None) -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--jdbc-url", default="jdbc:sqlite:legacy.db")
    ap.add_argument("--root", default="lakehouse")
    ap.add_argument("--catalog")
    ap.add_argument("--full", action="store_true")
    a = ap.parse_args(argv)
    lake = Lake(get_spark(), root=None if a.catalog else a.root, catalog=a.catalog)
    print(run(lake, a.jdbc_url, full=True if a.full else None))


if __name__ == "__main__":
    main()
