"""Acceptance tests: the policy is valid, compiles to the right Unity Catalog SQL, and means what it says for each person."""
import copy
import re
from datetime import date, datetime

import pytest
from pyspark.sql import functions as F

from governance import access, monitor, policy, retention, scanner

SARA, LI, OMAR, DANA, AUDIT, ENG, GUEST = ("sara@insure.example", "li@insure.example", "omar@insure.example",
                                           "dana@insure.example", "audit@firm.example", "eng@insure.example",
                                           "guest@insure.example")


# ---------------------------------------------------------------- the policy itself
@pytest.mark.parametrize("break_it, message", [
    (lambda p: p["classifications"]["internal"]["readers"].append("interns"), "unknown group interns"),
    (lambda p: p["tables"]["silver_claims"]["columns"]["notes"].pop("class"), "missing or unknown classification"),
    (lambda p: p["tables"]["silver_customers"]["columns"]["email"].pop("mask"), "needs a mask"),
    (lambda p: p["tables"]["silver_claims"].pop("retention"), "no retention rule"),
    (lambda p: p["groups"]["analysts"].pop("owner"), "has no owner"),
])
def test_a_broken_policy_is_rejected(built, break_it, message):
    bad = copy.deepcopy(built["p"])
    break_it(bad)
    with pytest.raises(policy.PolicyError, match=message):
        policy.validate(bad)


def test_compiled_sql_tags_grants_masks_and_filters(built):
    p = built["p"]
    sql = policy.compile_sql(p)
    assert sql == policy.compile_sql(p)                                    # deterministic: reviewable diffs
    assert "ALL PRIVILEGES" not in sql and "GRANT ALL" not in sql
    for t, spec in p["tables"].items():
        for col, cs in spec["columns"].items():
            assert f"{t} ALTER COLUMN {col} SET TAGS ('classification' = '{cs['class']}')" in sql
            masked = f"{t} ALTER COLUMN {col} SET MASK" in sql
            assert masked == (cs["class"] in ("confidential", "restricted")), f"{t}.{col}"
    assert re.findall(r"GRANT SELECT ON TABLE \S+ TO `external_auditors`", sql) == \
        ["GRANT SELECT ON TABLE workspace.claims.gold_claims_monthly TO `external_auditors`"]
    assert sql.count("SET ROW FILTER") == 2
    assert all(l.startswith(("CREATE OR REPLACE", "ALTER", "GRANT", "USE", "--")) or not l for l in sql.splitlines())


# ---------------------------------------------------------------- what each person sees
def test_an_adjuster_sees_only_their_region_with_ids_masked(built):
    df = built["reader"].read(SARA, "silver_claims", "claim handling")
    assert df.count() == built["truth"]["claims_by_region"]["north"]
    assert df.where("region <> 'north'").count() == 0
    assert {r.notes for r in df.select("notes").distinct().collect()} == {"[REDACTED]"}
    assert df.where("amount % 1000 <> 0").count() > 0                       # amounts in clear
    c = built["reader"].read(SARA, "silver_customers").collect()
    assert all(re.fullmatch(r"\*\*\*-\*\*-\d{4}", r.national_id) for r in c)


def test_an_analyst_sees_all_regions_but_no_personal_data(built):
    df = built["reader"].read(OMAR, "silver_customers", "monthly report")
    assert df.count() == built["truth"]["customers"]
    rows = df.collect()
    assert all(r.national_id is None for r in rows)
    assert all(re.fullmatch(r"([A-Z]\. ?)+", r.full_name) for r in rows)
    assert all(r.email.startswith("***@") for r in rows)
    claims = built["reader"].read(OMAR, "silver_claims")
    assert claims.where("amount % 1000 <> 0").count() == 0 and claims.where("notes IS NOT NULL").count() == 0


def test_a_fraud_investigator_sees_everything(built):
    df = built["reader"].read(DANA, "silver_claims", "case 4471")
    assert df.count() == built["truth"]["claims"]
    assert df.where(F.col("notes").contains("@")).count() > 0


def test_auditors_get_aggregates_only_and_strangers_get_nothing(built):
    r = built["reader"]
    assert r.read(AUDIT, "gold_claims_monthly", "annual audit").count() > 0
    for user, table in [(AUDIT, "silver_claims"), (AUDIT, "silver_customers"), (GUEST, "gold_claims_monthly")]:
        with pytest.raises(access.AccessDenied):
            r.read(user, table)


def test_no_region_attribute_means_no_rows_not_all_rows(built):
    p = copy.deepcopy(built["p"])
    p["users"]["new@insure.example"] = {"groups": ["claims_adjusters"]}     # forgot to set the region
    with pytest.raises(access.AccessDenied, match="no region attribute"):
        access.SecureReader(built["lake"], p).read("new@insure.example", "silver_claims")


def test_every_read_and_every_denial_is_audited(built):
    log = built["lake"].read("audit_access_log").where(F.col("event_time") > F.lit(datetime(2026, 12, 1)))
    sara = log.where(f"user_name = '{SARA}' AND table_name = 'silver_claims'").first()
    assert sara.decision == "allowed" and sara.row_filter_applied and set(sara.columns_masked.split(",")) == {"notes"}
    assert log.where(f"user_name = '{GUEST}' AND decision = 'denied'").count() >= 1


# ---------------------------------------------------------------- finding problems
def test_scanner_is_clean_for_the_current_policy(built):
    assert scanner.scan(built["lake"], built["p"]) == []


def test_scanner_finds_personal_data_in_free_text(built):
    p = copy.deepcopy(built["p"])
    p["tables"]["silver_claims"]["columns"]["notes"] = {"class": "internal"}   # how the first version of the policy looked
    f = scanner.scan(built["lake"], p)
    notes = [x for x in f if x["column"] == "notes"]
    assert len(notes) == 1 and set(notes[0]["hits"]) == {"email", "national_id"}
    assert notes[0]["recommendation"] == "restricted"


def test_scanner_finds_unclassified_columns(built):
    p = copy.deepcopy(built["p"])
    del p["tables"]["silver_claims"]["columns"]["adjuster_id"]
    assert any(x["column"] == "adjuster_id" and x["classification"] == "unclassified" for x in scanner.scan(built["lake"], p))


def test_anomalies_off_hours_spike_and_denials(built):
    a = monitor.anomalies(built["lake"]).collect()
    found = {(r.user_name, r.finding) for r in a}
    assert (OMAR, "off_hours_access") in found and (OMAR, "volume_spike") in found
    assert (GUEST, "access_denied") in found
    assert not any(u == SARA for u, _ in found)                            # normal behaviour raises nothing


def test_access_review_recommends_revoking_unused_grants(built):
    rows = monitor.access_review(built["lake"], built["p"], as_of=date(2026, 12, 10))
    rec = {(r["table"], r["group"]): r["recommendation"] for r in rows}
    assert rec[("silver_claims", "claims_adjusters")] == "keep"
    assert rec[("silver_customers", "data_engineers")] == "revoke"         # never used
    assert rec[("gold_claims_monthly", "external_auditors")] == "keep"      # used today in this test run


def test_zz_retention_deletes_only_what_has_expired(built):
    lake, today = built["lake"], date(2026, 12, 10)
    cutoff = lake.spark.range(1).select(F.date_sub(F.lit(today), 2555)).first()[0]
    expected = built["truth"]["claims_before"](cutoff)
    log = {r["table"]: r["deleted"] for r in retention.enforce(lake, built["p"], today, vacuum_hours=0)}
    assert log["silver_claims"] == expected > 0
    assert lake.read("silver_claims").where(F.col("filed_date") < F.lit(cutoff)).count() == 0
    assert lake.read("silver_claims").count() == built["truth"]["claims"] - expected
    assert lake.read("ops_retention_log").count() == len(built["p"]["tables"])


def test_committed_sql_matches_the_policy(built):
    """The reviewed SQL in the repo must be what the policy compiles to: nobody hand-edits grants."""
    import os
    path = os.path.join(os.path.dirname(__file__), "..", "sql", "02_policy_compiled.sql")
    assert open(path).read() == policy.compile_sql(built["p"]), "run: python -m governance.pipeline --compile-sql sql/02_policy_compiled.sql"
