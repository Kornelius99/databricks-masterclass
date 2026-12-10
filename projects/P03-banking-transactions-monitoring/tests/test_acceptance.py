"""Acceptance tests: each one is a promise the bank's operations and compliance teams rely on."""
from datetime import date
from decimal import Decimal

from pyspark.sql import functions as F

from banking import pipeline


def test_every_row_is_accounted_for(built):
    lake, runs = built["lake"], built["runs"]
    bronze = lake.read("bronze_transactions").count()
    assert bronze == sum(r["bronze"] for r in runs)
    assert bronze == sum(r["quarantined"] + r["inserted"] + r["duplicates"] for r in runs)


def test_bad_rows_are_quarantined_with_the_right_reason(built):
    got = {r.reject_reason: r["count"] for r in built["lake"].read("silver_quarantine").groupBy("reject_reason").count().collect()}
    assert got == {k: v for k, v in built["planted"]["bad"].items() if v}


def test_resent_transactions_are_counted_once(built):
    lake, p = built["lake"], built["planted"]
    tx = lake.read("silver_transactions")
    assert tx.groupBy("txn_id").count().where("count > 1").count() == 0
    assert tx.count() == p["true_txns"] - 1                 # every real transaction except the one that never arrived
    assert sum(r["duplicates"] for r in built["runs"]) == p["resent"]


def test_late_transactions_are_booked_on_the_day_they_happened(built):
    tx = built["lake"].read("silver_transactions")
    late = {t: (d, lag) for t, d, lag in built["planted"]["late"]}
    rows = tx.where(F.col("txn_id").isin(list(late))).select("txn_id", "txn_date", "late_days").collect()
    assert len(rows) == len(late)
    for r in rows:
        assert (r.txn_date, r.late_days) == late[r.txn_id]


def test_timing_breaks_clear_when_the_late_file_arrives(built):
    early = built["early_recon"]
    assert len(early) > 0, "the first run should see breaks caused by data that had not arrived yet"
    final = built["lake"].read("gold_recon").where("status != 'matched'").select("account_id").distinct().collect()
    assert {r.account_id for r in final} == {built["planted"]["lost"]["account_id"]}


def test_a_lost_transaction_is_found_as_a_real_break(built):
    lost = built["planted"]["lost"]
    br = built["lake"].read("gold_recon").where("status != 'matched'").orderBy("balance_date").collect()
    assert br[0].balance_date == lost["date"]                # the break starts the day it happened
    assert all(r.account_id == lost["account_id"] for r in br)
    assert all(r.difference == lost["amount"] for r in br)   # lake is higher by exactly the missing debit
    assert br[-1].balance_date == built["planted"]["days"][-1]


def test_alerts_match_the_planted_cases_exactly(built):
    got = {}
    for r in built["lake"].read("gold_alerts").select("rule_id", "txn_id").collect():
        got.setdefault(r.rule_id, set()).add(r.txn_id)
    assert got == {k: set(v) for k, v in built["planted"]["alerts"].items()}


def test_structuring_is_caught_across_midnight(built):
    rows = built["lake"].read("gold_alerts").where("rule_id = 'STRUCTURING' AND account_id = 'ACC0023'").collect()
    assert len(rows) == 1 and rows[0].txn_ts.date() == date(2026, 11, 11)


def test_balances_equal_opening_plus_movements(built):
    lake = built["lake"]
    acc = {r.account_id: r.opening_balance for r in lake.read("silver_accounts").collect()}
    net = {r.account_id: r.s for r in lake.read("silver_transactions").groupBy("account_id").agg(F.sum("signed_amount").alias("s")).collect()}
    last = built["planted"]["days"][-1]
    for r in lake.read("gold_daily_balances").where(F.col("balance_date") == F.lit(last)).collect():
        assert r.closing_balance == acc[r.account_id] + net.get(r.account_id, Decimal(0))


def test_rerun_loads_nothing_and_changes_nothing(built):
    lake = built["lake"]
    before = (lake.read("silver_transactions").count(), lake.read("gold_alerts").count(),
              lake.read("gold_daily_balances").agg(F.sum("closing_balance")).first()[0])
    r = pipeline.run(lake, built["landing"])
    assert r["files"] == [] and r["inserted"] == 0 and r["new_alerts"] == 0
    after = (lake.read("silver_transactions").count(), lake.read("gold_alerts").count(),
             lake.read("gold_daily_balances").agg(F.sum("closing_balance")).first()[0])
    assert before == after


def test_an_investigators_decision_survives_a_rerun(built):
    lake = built["lake"]
    one = lake.read("gold_alerts").where("rule_id = 'LARGE_CASH'").first().alert_id
    lake.delta("gold_alerts").update(F.col("alert_id") == one, {"status": F.lit("closed_false_positive")})
    assert pipeline.merge_alerts(lake, pipeline.detect_alerts(lake), "rerun") == 0
    assert lake.read("gold_alerts").where(F.col("alert_id") == one).first().status == "closed_false_positive"


def test_changing_a_threshold_needs_no_code_change(built, monkeypatch):
    lake = built["lake"]
    monkeypatch.setitem(pipeline.RULES, "LARGE_CASH", {"min_amount": 9000})
    hits = pipeline.detect_alerts(lake).where("rule_id = 'LARGE_CASH'").count()
    assert hits == 2 + 7                                       # now the 7 structuring deposits are large cash too
