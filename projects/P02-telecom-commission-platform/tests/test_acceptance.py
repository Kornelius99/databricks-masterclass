"""Acceptance checks for the commission platform."""
import csv
import shutil
from decimal import Decimal

from pyspark.sql import functions as F, Window

from commission import pipeline


def test_completed_sales_equal_paid_plus_unassigned(built):
    r = pipeline.reconcile(built["lake"])
    assert r["completed_orders"] == r["paid_orders"] + r["unassigned_orders"]
    assert r["completed_value"] == r["paid_value"] + r["unassigned_value"]


def test_no_order_is_paid_twice(built):
    fact = built["lake"].read("fact_commission")
    assert fact.count() == fact.select("order_id").distinct().count()


def test_silver_keeps_the_latest_version_of_every_order(built):
    lake = built["lake"]
    b = lake.read("bronze_orders").withColumn("ts", F.col("updated_at").cast("timestamp"))
    latest = (b.withColumn("rn", F.row_number().over(Window.partitionBy("order_id").orderBy(F.desc("ts"))))
              .where("rn = 1").select("order_id", F.col("status").alias("expected")))
    wrong = lake.read("silver_orders").join(latest, "order_id").where("status != expected").count()
    assert wrong == 0


def test_cancelled_orders_are_never_paid(built):
    lake = built["lake"]
    cancelled = lake.read("silver_orders").where("status = 'cancelled'").select("order_id")
    assert lake.read("fact_commission").join(cancelled, "order_id").count() == 0


def test_commission_uses_the_team_at_the_time_of_the_sale(built):
    lake = built["lake"]
    versions = lake.read("dim_agent").groupBy("agent_id").count().where("count > 1").select("agent_id")
    assert versions.count() == built["planted"]["team_changes"]
    paid = lake.read("fact_commission").join(versions, "agent_id")
    agents = lake.read("dim_agent")
    checked = paid.alias("p").join(agents.alias("a"),
                                   (F.col("p.agent_id") == F.col("a.agent_id"))
                                   & (F.col("p.order_date") >= F.col("a.valid_from"))
                                   & (F.col("p.order_date") < F.col("a.valid_to")))
    assert checked.count() == paid.count() > 0
    assert checked.where("p.team_at_sale != a.team").count() == 0


def test_orders_from_unknown_agents_are_unassigned_not_lost(built):
    lake = built["lake"]
    orphans = lake.read("silver_orders").where("status = 'completed' AND agent_id = 'A999'").count()
    reasons = {r[0]: r[1] for r in lake.read("gold_unassigned_orders").groupBy("unassigned_reason").count().collect()}
    assert reasons.get("unknown_agent", 0) == orphans > 0


def test_campaign_rule_wins_inside_its_dates(built):
    f = built["lake"].read("fact_commission").where("product = 'broadband_500'")
    inside = f.where("order_date BETWEEN '2026-11-20' AND '2026-11-30'")
    assert inside.count() > 0 and inside.where("commission != 60").count() == 0
    assert f.where("order_date < '2026-11-20'").where("commission != 40").count() == 0


def test_rerun_loads_nothing_new_and_changes_nothing(built):
    lake = built["lake"]
    before = pipeline.reconcile(lake)
    again = pipeline.run(lake, built["landing"])
    assert again["loaded"] == []
    assert pipeline.reconcile(lake) == before


def _rules_copy(built, name, edit):
    landing = str(built["base"] / name)
    shutil.copytree(built["landing"], landing)
    path = f"{landing}/commission_rules.csv"
    rows = list(csv.DictReader(open(path)))
    rows = edit(rows)
    with open(path, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=rows[0].keys()); w.writeheader(); w.writerows(rows)
    return landing


def test_changing_a_rate_needs_no_code_change(built):
    lake = built["lake"]
    old = {r[0]: r[1] for r in lake.read("fact_commission").groupBy("rule_id").agg(F.sum("commission")).collect()}
    landing = _rules_copy(built, "rules_6pct", lambda rows: [dict(r, rate_pct="6.0") if r["rule_id"] == "R01" else r for r in rows])
    try:
        pipeline.build_commission(lake, landing)
        new = {r[0]: r[1] for r in lake.read("fact_commission").groupBy("rule_id").agg(F.sum("commission")).collect()}
        assert abs(new["R01"] - old["R01"] * Decimal("1.2")) < Decimal("1.00")   # per-order rounding
        assert all(new[k] == old[k] for k in old if k != "R01")
    finally:
        pipeline.build_commission(lake, built["landing"])


def test_two_rules_with_the_same_priority_are_flagged_not_guessed(built):
    lake = built["lake"]
    clash = lambda rows: rows + [dict(rows[2], rule_id="R99", flat_amount="30", campaign="duplicate")]
    landing = _rules_copy(built, "rules_clash", clash)
    try:
        r = pipeline.build_commission(lake, landing)            # still reconciles
        reasons = {x[0]: x[1] for x in lake.read("gold_unassigned_orders").groupBy("unassigned_reason").count().collect()}
        assert reasons.get("ambiguous_rule", 0) > 0
        assert lake.read("fact_commission").where("product = 'broadband_100'").count() == 0
        assert r["completed_orders"] == r["paid_orders"] + r["unassigned_orders"]
    finally:
        pipeline.build_commission(lake, built["landing"])
