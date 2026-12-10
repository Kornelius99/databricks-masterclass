"""The project is done when these pass, not when the code runs once."""
from datetime import date

import pytest
from pyspark.sql import functions as F

from retail import pipeline


def totals(lake):
    silver = lake.read("silver_sales").agg(F.count("*"), F.sum("revenue")).first()
    gold = lake.read("gold_daily_sales").agg(F.sum("revenue")).first()[0]
    return silver[0], silver[1], gold


def test_gold_revenue_equals_silver_revenue(built):
    _, silver_rev, gold_rev = totals(built["lake"])
    assert gold_rev == silver_rev


def test_no_row_is_lost_between_bronze_and_silver(built):
    for r in built["results"]:
        assert r["bronze_rows"] == r["duplicates_removed"] + r["quarantined"] + r["silver_rows"]


def test_every_planted_problem_is_quarantined_with_a_reason(built):
    reasons = {r["reject_reason"]: r["count"] for r in
               built["lake"].read("quarantine_sales").groupBy("reject_reason").count().collect()}
    p = built["planted"]
    assert reasons.get("qty_not_positive", 0) == p["bad_qty"]
    assert reasons.get("unknown_product", 0) == p["unknown_product"]
    assert reasons.get("price_not_numeric", 0) == p["bad_price"]
    assert reasons.get("unknown_store", 0) == p["unknown_store"]
    assert sum(r["duplicates_removed"] for r in built["results"]) == p["duplicates"]


def test_order_id_is_unique_in_silver(built):
    silver = built["lake"].read("silver_sales")
    assert silver.count() == silver.select("order_id").distinct().count()


def test_rerunning_a_day_does_not_double_the_numbers(built):
    lake, before = built["lake"], totals(built["lake"])
    pipeline.run_day(lake, built["landing"], date(2026, 11, 3))
    assert totals(lake) == before


def test_reconciliation_fails_loudly_when_rows_go_missing(built):
    bad_stats = {"bronze_rows": 100, "duplicates_removed": 1, "quarantined": 2, "silver_rows": 96}
    with pytest.raises(pipeline.ReconciliationError):
        pipeline.reconcile(built["lake"], date(2026, 11, 2), bad_stats)
