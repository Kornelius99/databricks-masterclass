"""Acceptance tests for the streaming pipeline."""
from decimal import Decimal

from pyspark.sql import functions as F

from orders_rt import pipeline


def test_every_event_line_is_accounted_for(built):
    lake, t = built["lake"], built["truth"]
    bronze = lake.read("bronze_events").count()
    assert bronze == t["events"] + t["resent"] + sum(t["bad"].values())
    assert bronze == lake.read("silver_quarantine").count() + lake.read("silver_events").count() + t["resent"]


def test_bad_lines_are_quarantined_with_a_reason(built):
    got = {r.reject_reason: r["count"] for r in built["lake"].read("silver_quarantine").groupBy("reject_reason").count().collect()}
    assert got == built["truth"]["bad"]


def test_redelivered_events_are_stored_once(built):
    ev = built["lake"].read("silver_events")
    assert ev.count() == built["truth"]["events"]
    assert ev.select("event_id").distinct().count() == ev.count()


def test_order_status_is_right_even_when_events_arrive_out_of_order(built):
    orders = {r.order_id: r.status for r in built["lake"].read("silver_orders").collect()}
    assert orders == built["truth"]["final_status"]
    for oid in built["truth"]["out_of_order"]:
        assert orders[oid] == "shipped"            # the late `paid` did not move it backwards


def test_events_per_order_are_counted_across_batches(built):
    lake = built["lake"]
    per_order = {r.order_id: r["count"] for r in lake.read("silver_events").groupBy("order_id").count().collect()}
    assert {r.order_id: r.n_events for r in lake.read("silver_orders").collect()} == per_order


def test_exact_sales_match_the_truth_including_the_late_event(built):
    exact = {r.window_start: (r.paid_orders, float(r.paid_amount)) for r in built["lake"].read("gold_sales_10min").collect()}
    truth = {w: (n, a) for w, (n, a) in built["truth"]["paid_by_window"].items()}
    assert exact == truth


def test_live_stream_drops_only_the_event_beyond_the_watermark(built):
    lake, late = built["lake"], built["truth"]["too_late"]
    exact = {r.window_start: (r.paid_orders, r.paid_amount) for r in lake.read("gold_sales_10min").collect()}
    live = {r.window_start: (r.paid_orders, r.paid_amount) for r in lake.read("gold_live_sales_10min").collect()}
    assert len(live) >= 6
    for w, (n, amt) in live.items():
        if w == late["window"]:
            assert (n, amt) == (exact[w][0] - 1, exact[w][1] - Decimal(str(late["amount"])))
        else:
            assert (n, amt) == exact[w]               # duplicates were removed inside the watermark too


def test_restart_reads_only_new_files(built):
    first, second = built["runs"]
    assert first["bronze_rows"] + second["bronze_rows"] == built["lake"].read("bronze_events").count()
    assert first["bronze_rows"] > 0 and second["bronze_rows"] > 0


def test_rerun_with_no_new_files_does_nothing(built):
    lake = built["lake"]
    before = [lake.read(t).count() for t in ("bronze_events", "silver_events", "silver_orders", "gold_sales_10min")]
    r = pipeline.run(lake, built["landing"], built["cps"])
    assert r["bronze_rows"] == 0 and r["silver_rows"] == 0
    assert [lake.read(t).count() for t in ("bronze_events", "silver_events", "silver_orders", "gold_sales_10min")] == before


def test_a_retried_micro_batch_changes_nothing(built):
    lake = built["lake"]
    snap = lambda: (lake.read("silver_events").count(), lake.read("silver_quarantine").count(),   # noqa: E731
                    sorted((r.order_id, r.status, r.n_events) for r in lake.read("silver_orders").collect()),
                    sorted((r.window_start, r.paid_amount) for r in lake.read("gold_sales_10min").collect()))
    before = snap()
    replay = lake.read("bronze_events").where(F.col("_source_file") == built["truth"]["files"][3])
    pipeline.process_silver_batch(lake, replay, batch_id=3)
    assert snap() == before


def test_progress_is_logged_with_the_watermark(built):
    p = built["lake"].read("ops_stream_progress")
    assert {r.query for r in p.select("query").distinct().collect()} == {"bronze", "silver", "live"}
    assert p.where("query = 'live' AND watermark IS NOT NULL AND watermark > '2026-11-27T10'").count() > 0
