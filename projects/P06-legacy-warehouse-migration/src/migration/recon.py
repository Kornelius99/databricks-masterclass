"""A config-driven reconciliation framework: prove the lakehouse equals the legacy warehouse before you switch it off.

For every table it compares a legacy SQL query (written independently, on the legacy side) with the migrated table:
  row_count, distinct_keys, sum(<measure>), min/max(<date>), nulls(<column>)       -> cheap, catch most problems
  row_hash: a hash of every compared column, joined on the key                     -> finds the exact rows and columns
And for every report the business trusts, the legacy view vs the new gold table.

Results go to ops_recon_results (one row per check) and ops_recon_row_diffs (sample of differing rows).
"""
from __future__ import annotations

import uuid
from functools import reduce
from datetime import datetime, timezone
from decimal import Decimal

from pyspark.sql import DataFrame
from pyspark.sql import functions as F

from migration.lake import Lake
from migration.migrate import jdbc

# Legacy-side SQL is deliberately written by hand, not generated from the migration code.
# If both sides used the same translation, a bug in it would reconcile perfectly.
SPECS = {
    "customers": {
        "legacy": "SELECT TRIM(customer_id) AS customer_id, full_name, LOWER(NULLIF(TRIM(email), '')) AS email, country, "
                  "created_at FROM dbo_customers",
        "schema": "customer_id STRING, full_name STRING, email STRING, country STRING, created_at STRING",
        "target": "silver_customers", "keys": ["customer_id"],
        "types": {"created_at": "timestamp"},
        "measures": [], "dates": ["created_at"], "nulls": ["email"]},
    "products": {
        "legacy": "SELECT product_id, product_name, category, ROUND(list_price, 2) AS list_price FROM dbo_products",
        "schema": "product_id INT, product_name STRING, category STRING, list_price DOUBLE",
        "target": "silver_products", "keys": ["product_id"],
        "types": {"product_id": "int", "list_price": "decimal(10,2)"},
        "measures": ["list_price"], "dates": [], "nulls": []},
    "orders": {
        "legacy": "SELECT order_id, TRIM(customer_id) AS customer_id, "
                  "substr(order_date, 7, 4) || '-' || substr(order_date, 4, 2) || '-' || substr(order_date, 1, 2) AS order_date, "
                  "CASE status WHEN 'C' THEN 'completed' WHEN 'X' THEN 'cancelled' WHEN 'P' THEN 'pending' ELSE 'unknown' END AS status, "
                  "channel FROM dbo_orders",
        "schema": "order_id LONG, customer_id STRING, order_date STRING, status STRING, channel STRING",
        "target": "silver_orders", "keys": ["order_id"],
        "types": {"order_id": "long", "order_date": "date"},
        "measures": [], "dates": ["order_date"], "nulls": ["customer_id"]},
    "order_lines": {
        "legacy": "SELECT order_id, line_no, product_id, qty, unit_price_cents / 100.0 AS unit_price, "
                  "IFNULL(discount_pct, 0) AS discount_pct, "
                  "ROUND(qty * unit_price_cents * (100 - IFNULL(discount_pct, 0)) / 10000.0, 2) AS net_amount FROM dbo_order_lines",
        "schema": "order_id LONG, line_no INT, product_id INT, qty INT, unit_price DOUBLE, discount_pct DOUBLE, net_amount DOUBLE",
        "target": "silver_order_lines", "keys": ["order_id", "line_no"],
        "types": {"order_id": "long", "line_no": "int", "product_id": "int", "qty": "int", "unit_price": "decimal(12,2)",
                  "discount_pct": "decimal(5,2)", "net_amount": "decimal(14,2)"},
        "measures": ["qty", "unit_price", "net_amount"], "dates": [], "nulls": [],
        # KD-01 (known difference, signed off): legacy rounds line amounts in floating point, so x.xx5 sometimes rounds down.
        # The lakehouse uses decimal HALF_UP. Allowed: up to 1 cent per line.
        "tolerance": {"net_amount": Decimal("0.01")}},
}
REPORTS = {
    "monthly_revenue": {"legacy": "SELECT month, country, orders, revenue FROM vw_monthly_revenue",
                        "schema": "month STRING, country STRING, orders LONG, revenue DOUBLE",
                        "target": "gold_monthly_revenue", "keys": ["month", "country"],
                        "exact": ["orders"], "tolerance": {"revenue": Decimal("0.01")}},   # legacy sums floats; 1 cent is allowed
}


class ReconciliationFailed(Exception):
    pass


def _cast(df: DataFrame, types: dict) -> DataFrame:
    for c, t in types.items():
        if c in df.columns:
            df = df.withColumn(c, F.col(c).cast(t))
    return df


def _row_hash(df: DataFrame, cols: list[str]) -> DataFrame:
    return df.withColumn("_hash", F.sha2(F.concat_ws("||", *[F.coalesce(F.col(c).cast("string"), F.lit("<null>")) for c in cols]), 256))


def reconcile_table(lake: Lake, url: str, name: str, target: DataFrame | None = None, run_id: str = "adhoc") -> list[dict]:
    spec = SPECS[name]
    src = _cast(jdbc(lake.spark, url, spec["legacy"], schema=spec["schema"]), spec["types"]).cache()
    cols = src.columns
    if target is None:
        target = lake.read(spec["target"]).where("NOT is_deleted")
    tgt = _cast(target.select(*cols), spec["types"]).cache()
    keys = spec["keys"]
    res = []

    def check(kind, s, t, ok=None):
        res.append({"run_id": run_id, "object": name, "check": kind, "source_value": str(s), "target_value": str(t),
                    "status": "pass" if (s == t if ok is None else ok) else "fail"})

    check("row_count", src.count(), tgt.count())
    check("distinct_keys", src.select(*keys).distinct().count(), tgt.select(*keys).distinct().count())
    tol = spec.get("tolerance", {})
    n_rows = src.count()
    for m in spec["measures"]:
        s_, t_ = src.agg(F.sum(m)).first()[0], tgt.agg(F.sum(m)).first()[0]
        if m in tol:
            check(f"sum({m})", s_, t_, ok=s_ is not None and t_ is not None and abs(s_ - t_) <= tol[m] * n_rows)
        else:
            check(f"sum({m})", s_, t_)
    for d in spec["dates"]:
        check(f"min({d})", src.agg(F.min(d)).first()[0], tgt.agg(F.min(d)).first()[0])
        check(f"max({d})", src.agg(F.max(d)).first()[0], tgt.agg(F.max(d)).first()[0])
    for n in spec["nulls"]:
        check(f"nulls({n})", src.where(F.col(n).isNull()).count(), tgt.where(F.col(n).isNull()).count())

    compared = [c for c in cols if c not in keys and c not in tol]      # tolerance columns are compared by value below
    a = _row_hash(src, compared).alias("a")
    b = _row_hash(tgt, compared).alias("b")
    j = a.join(b, keys, "full")
    out_of_tol = [F.abs(F.col(f"a.{c}") - F.col(f"b.{c}")) > t for c, t in tol.items()]
    diffs = j.where(reduce(lambda x, y: x | y, [F.col("a._hash").isNull(), F.col("b._hash").isNull(),
                                                 F.col("a._hash") != F.col("b._hash")] + out_of_tol))
    diff_cols = F.array_compact(F.array(*[F.when(~F.col(f"a.{c}").eqNullSafe(F.col(f"b.{c}")), F.lit(c)) for c in compared] +
                                        [F.when(F.abs(F.col(f"a.{c}") - F.col(f"b.{c}")) > t, F.lit(c)) for c, t in tol.items()]))
    detail = (diffs.select(*keys,
                           F.when(F.col("b._hash").isNull(), "missing_in_target")
                            .when(F.col("a._hash").isNull(), "missing_in_source").otherwise("mismatch").alias("kind"),
                           diff_cols.alias("columns"))
              .withColumn("object", F.lit(name)).withColumn("run_id", F.lit(run_id)).cache())
    counts = {r.kind: r["count"] for r in detail.groupBy("kind").count().collect()}
    check("row_hash", 0, sum(counts.values()), ok=not counts)
    res[-1]["target_value"] = str(counts or 0)
    if counts:
        sample = detail.select("run_id", "object", F.to_json(F.struct(*keys)).alias("key"), "kind",
                               F.concat_ws(",", "columns").alias("columns")).limit(50)
        lake.write(sample, "ops_recon_row_diffs", mode="append")
    for x in (src, tgt, detail):
        x.unpersist()
    return res


def reconcile_report(lake: Lake, url: str, name: str, run_id: str = "adhoc") -> list[dict]:
    spec = REPORTS[name]
    src = jdbc(lake.spark, url, spec["legacy"], schema=spec["schema"]).withColumn("revenue", F.col("revenue").cast("decimal(16,2)"))
    tgt = lake.read(spec["target"])
    keys = spec["keys"]
    j = src.alias("a").join(tgt.alias("b"), keys, "full")
    conds = [F.col("a.orders").isNull(), F.col("b.orders").isNull()]
    conds += [F.col(f"a.{c}") != F.col(f"b.{c}") for c in spec["exact"]]
    conds += [F.abs(F.col(f"a.{c}") - F.col(f"b.{c}")) > tol for c, tol in spec["tolerance"].items()]
    bad = j.where(reduce(lambda x, y: x | y, conds))
    n_bad, n = bad.count(), j.count()
    return [{"run_id": run_id, "object": name, "check": "report_parity", "source_value": str(src.count()),
             "target_value": f"{n - n_bad}/{n} rows equal", "status": "pass" if n_bad == 0 else "fail"}]


def reconcile_all(lake: Lake, url: str, strict: bool = True) -> dict:
    run_id = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S") + "-" + uuid.uuid4().hex[:6]
    rows = []
    for name in SPECS:
        rows += reconcile_table(lake, url, name, run_id=run_id)
    for name in REPORTS:
        rows += reconcile_report(lake, url, name, run_id=run_id)
    lake.write(lake.spark.createDataFrame(rows).withColumn("checked_at", F.current_timestamp()), "ops_recon_results", mode="append")
    failed = [r for r in rows if r["status"] == "fail"]
    if failed and strict:
        raise ReconciliationFailed("; ".join(f"{r['object']}.{r['check']}: {r['source_value']} vs {r['target_value']}" for r in failed))
    return {"run_id": run_id, "checks": len(rows), "failed": len(failed)}


def main(argv=None) -> None:
    import argparse
    from migration.lake import get_spark
    ap = argparse.ArgumentParser(description="Reconcile the lakehouse against the legacy warehouse")
    ap.add_argument("--jdbc-url", default="jdbc:sqlite:legacy.db")
    ap.add_argument("--root", default="lakehouse")
    ap.add_argument("--catalog")
    ap.add_argument("--report-only", action="store_true", help="record failures but don't fail the job")
    a = ap.parse_args(argv)
    lake = Lake(get_spark(), root=None if a.catalog else a.root, catalog=a.catalog)
    print(reconcile_all(lake, a.jdbc_url, strict=not a.report_only))


if __name__ == "__main__":
    main()
