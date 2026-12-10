"""Acceptance tests: the migration is right, and the reconciliation framework would notice if it weren't."""
import sqlite3
from decimal import Decimal

import pytest
from pyspark.sql import functions as F

from migration import recon


# ---------------------------------------------------------------- the migration
def test_full_load_reconciles_on_every_check(built):
    full_recon = built["recon"][0]
    assert full_recon["failed"] == 0 and full_recon["checks"] == 23


def test_big_tables_are_read_in_parallel_ranges(built):
    assert built["full"]["partitions"]["orders"] == 4
    assert built["full"]["partitions"]["order_lines"] == 4


def test_legacy_habits_are_translated(built):
    lake = built["lake"]
    c, o, line = lake.read("silver_customers"), lake.read("silver_orders"), lake.read("silver_order_lines")
    assert c.where(F.col("customer_id") != F.trim("customer_id")).count() == 0         # CHAR padding gone
    assert o.where(F.length("customer_id") != 7).count() == 0
    con = sqlite3.connect(built["db"])
    blanks = con.execute("SELECT COUNT(*) FROM dbo_customers WHERE email = ''").fetchone()[0]
    assert c.where("email IS NULL").count() == blanks > 0                               # '' became NULL
    assert {r.status for r in o.select("status").distinct().collect()} <= {"completed", "cancelled", "pending"}
    assert dict(o.dtypes)["order_date"] == "date"
    cents = con.execute("SELECT unit_price_cents FROM dbo_order_lines WHERE order_id = 1 AND line_no = 1").fetchone()[0]
    assert line.where("order_id = 1 AND line_no = 1").first().unit_price == Decimal(cents) / 100


def test_the_new_report_matches_the_legacy_report(built):
    rows = built["lake"].read("ops_recon_results").where("check = 'report_parity'").collect()
    assert rows and all(r.status == "pass" for r in rows)


def test_incremental_reads_only_what_changed(built):
    ch, ext = built["changes"], built["inc"]["extracted"]
    assert built["inc"]["mode"] == "incremental"
    assert ext["customers"] == ch["customers_updated"]
    assert ext["orders"] == ch["orders_inserted"] + ch["orders_cancelled"] + 1          # + the order whose lines were edited
    assert built["recon"][1]["failed"] == 0


def test_hard_deletes_in_legacy_become_soft_deletes_with_their_lines(built):
    lake, purged = built["lake"], built["changes"]["orders_purged"]
    o = lake.read("silver_orders").where(F.col("order_id").isin(purged))
    assert o.count() == len(purged) and o.where("NOT is_deleted").count() == 0         # kept, flagged
    assert lake.read("silver_order_lines").where(F.col("order_id").isin(purged) & ~F.col("is_deleted")).count() == 0


def test_a_line_removed_in_legacy_is_removed_here(built):
    lake, edited = built["lake"], built["changes"]["order_edited"]
    n_legacy = sqlite3.connect(built["db"]).execute("SELECT COUNT(*) FROM dbo_order_lines WHERE order_id = ?", (edited,)).fetchone()[0]
    lines = lake.read("silver_order_lines").where(F.col("order_id") == edited)
    assert lines.where("NOT is_deleted").count() == n_legacy
    assert lines.where("is_deleted").count() == 1


def test_watermark_is_the_newest_row_read_not_the_clock(built):
    assert built["full"]["watermarks"]["orders"] == "2026-09-30 23:00:00"
    assert built["inc"]["watermarks"]["orders"] == "2026-10-01 22:00:00"


def test_a_rerun_reads_nothing(built):
    ext = built["again"]["extracted"]
    assert ext["customers"] == ext["orders"] == ext["order_lines"] == 0


# ---------------------------------------------------------------- the framework catches broken migrations
def _status(rows, check):
    return next(r for r in rows if r["check"] == check)


def _diffs(lake, run_id):
    return lake.read("ops_recon_row_diffs").where(F.col("run_id") == run_id).collect()


def test_recon_catches_a_unit_error(built):
    lake = built["lake"]
    broken = lake.read("silver_order_lines").where("NOT is_deleted").withColumn(
        "unit_price", F.when(F.col("order_id") == 7, F.col("unit_price") * 100).otherwise(F.col("unit_price")))
    rows = recon.reconcile_table(lake, built["url"], "order_lines", target=broken, run_id="sab-units")
    assert _status(rows, "sum(unit_price)")["status"] == "fail"
    d = _diffs(lake, "sab-units")
    assert d and all(r.kind == "mismatch" and "unit_price" in r.columns and '"order_id":7' in r.key for r in d)


def test_recon_catches_missing_rows_and_names_them(built):
    lake = built["lake"]
    broken = lake.read("silver_orders").where("NOT is_deleted AND order_id NOT IN (11, 12, 13)")
    rows = recon.reconcile_table(lake, built["url"], "orders", target=broken, run_id="sab-missing")
    assert _status(rows, "row_count")["status"] == "fail"
    d = _diffs(lake, "sab-missing")
    assert sorted(r.key for r in d) == ['{"order_id":11}', '{"order_id":12}', '{"order_id":13}']
    assert {r.kind for r in d} == {"missing_in_target"}


def test_recon_finds_one_changed_value_among_thousands(built):
    lake = built["lake"]
    broken = lake.read("silver_customers").where("NOT is_deleted").withColumn(
        "email", F.when(F.col("customer_id") == "C000042", F.lit("typo@example.com")).otherwise(F.col("email")))
    rows = recon.reconcile_table(lake, built["url"], "customers", target=broken, run_id="sab-email")
    assert _status(rows, "row_count")["status"] == "pass"                               # the cheap checks can't see it...
    d = _diffs(lake, "sab-email")
    assert [(r.key, r.kind, r.columns) for r in d] == [('{"customer_id":"C000042"}', "mismatch", "email")]   # ...the hash can


def test_tolerance_allows_one_cent_but_not_two(built):
    lake = built["lake"]
    base = lake.read("silver_order_lines").where("NOT is_deleted")
    one = base.withColumn("net_amount", F.when(F.col("order_id") == 5, F.col("net_amount") + Decimal("0.01")).otherwise(F.col("net_amount")))
    two = base.withColumn("net_amount", F.when(F.col("order_id") == 5, F.col("net_amount") + Decimal("0.02")).otherwise(F.col("net_amount")))
    assert _status(recon.reconcile_table(lake, built["url"], "order_lines", target=one, run_id="tol-1"), "row_hash")["status"] == "pass"
    assert _status(recon.reconcile_table(lake, built["url"], "order_lines", target=two, run_id="tol-2"), "row_hash")["status"] == "fail"


def test_strict_mode_stops_the_cutover(built, monkeypatch):
    lake = built["lake"]
    real = lake.read
    monkeypatch.setattr(lake, "read", lambda n: real(n).where("order_id <> 99") if n == "silver_orders" else real(n))
    with pytest.raises(recon.ReconciliationFailed, match="orders.row_count"):
        recon.reconcile_all(lake, built["url"])
