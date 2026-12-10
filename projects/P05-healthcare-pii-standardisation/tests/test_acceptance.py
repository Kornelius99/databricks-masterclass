"""Acceptance tests: standardisation, patient matching, privacy, and the right to erasure."""
import re

import pytest
from pyspark.sql import functions as F

from health import pipeline

_NOT_HEX = r"(?<![0-9a-fA-F]){}(?![0-9a-fA-F])"      # a sha2 hash is hex: digits inside it are not a phone number
PII_PATTERNS = {"national_id": re.compile(_NOT_HEX.format(r"(784\d{12}|784-\d{4}-\d{7}-\d)")),
                "email": re.compile(r"[\w.]+@[\w.]+\.\w+"),
                "phone": re.compile(_NOT_HEX.format(r"(\+?971[\d-]{8,}|05\d[ -]?\d{3}[ -]?\d{4})"))}
PII_COLUMNS = {"first_name", "last_name", "full_name", "dob", "phone", "email", "national_id", "mrn", "patient_no", "postcode", "raw"}


def _string_values(df):
    cols = [f.name for f in df.schema.fields if f.dataType.simpleString() == "string"]
    for row in df.select(*cols).collect():
        yield from (v for v in row if v)


def test_no_secret_no_run(monkeypatch):
    monkeypatch.delenv("PII_PEPPER", raising=False)
    with pytest.raises(pipeline.PipelineError):
        pipeline.pepper()


def test_the_same_person_at_two_hospitals_becomes_one_patient(built):
    lake, t = built["lake"], built["truth"]
    p = lake.read("silver_patients_pii")
    assert p.count() == t["people"]
    assert p.where(F.size("sites") == 2).count() == t["both_sites"]
    assert lake.read("silver_patient_xref").where("match_method = 'name_dob'").count() == t["matched_by_name_dob"]


def test_look_alikes_are_not_merged(built):
    lake = built["lake"]
    x = lake.read("silver_patient_xref")
    for pno in built["truth"]["lookalikes"]:
        row = x.where(F.col("source_patient_id") == pno).first()
        assert row.match_method == "unmatched"
        assert x.where(F.col("patient_key") == row.patient_key).count() == 1   # nobody else shares the key


def test_patient_key_cannot_be_rebuilt_without_the_secret(built):
    nid = built["truth"]["sample_pii"]["national_id"]
    key = built["lake"].read("silver_patient_xref").where(F.col("source_patient_id") == built["truth"]["sample_pii"]["mrn"]).first().patient_key
    s = built["lake"].spark
    assert s.range(1).select(F.sha2(F.lit("NID:" + nid), 256)).first()[0] != key
    assert s.range(1).select(F.sha2(F.lit(built["pepper"] + "NID:" + nid), 256)).first()[0] == key


def test_both_sites_end_up_in_one_standard(built):
    lake = built["lake"]
    p = lake.read("silver_patients_pii")
    assert p.where("dob IS NULL OR gender NOT IN ('M','F') OR NOT phone RLIKE '^\\\\+9715[0-9]{8}$'").count() == 0
    e = lake.read("silver_encounters")
    assert e.where(~F.col("diagnosis").rlike(pipeline.ICD10)).count() == 0
    assert {r.department for r in e.select("department").distinct().collect()} == \
        {"Cardiology", "Orthopaedics", "Emergency", "Paediatrics", "Oncology"}
    assert e.where("los_days < 0").count() == 0


def test_bad_encounters_are_quarantined_with_a_reason(built):
    lake, r = built["lake"], built["result"]
    got = {x.reject_reason: x["count"] for x in lake.read("silver_quarantine").groupBy("reject_reason").count().collect()}
    assert got == built["truth"]["bad"]
    assert r["duplicates"] == built["truth"]["duplicates"]
    assert r["encounters_raw"] == r["quarantined"] + r["encounters"] + r["duplicates"]


def test_readmissions_include_the_ones_at_the_other_hospital(built):
    f = built["lake"].read("gold_encounters_flagged").where("is_readmission")
    assert sorted(r.encounter_id for r in f.collect()) == built["truth"]["readmissions"]
    assert f.where("cross_site").count() == built["truth"]["cross_site_readmissions"]


def test_gold_tables_contain_no_personal_data(built):
    lake = built["lake"]
    for name in ["silver_encounters", "gold_encounters_flagged", "gold_department_monthly",
                 "gold_department_monthly_public", "gold_patient_profile"]:
        df = lake.read(name)
        assert not PII_COLUMNS & set(df.columns), name
        for v in _string_values(df):
            for kind, rx in PII_PATTERNS.items():
                assert not rx.search(v), f"{kind} found in {name}: {v}"


def test_small_counts_are_suppressed_before_publishing(built):
    lake = built["lake"]
    full = {(r.month, r.department): r for r in lake.read("gold_department_monthly").collect()}
    for r in lake.read("gold_department_monthly_public").collect():
        src = full[(r.month, r.department)]
        if src.encounters < pipeline.MIN_PUBLISHED_COUNT:
            assert r.suppressed and r.encounters is None and r.readmissions is None
        else:
            assert not r.suppressed and r.encounters == src.encounters


def test_zz_right_to_erasure_removes_a_patient_everywhere(built):
    """Runs last: it deletes data. After DELETE + VACUUM the person can't be found, not even by time travel."""
    lake, s = built["lake"], built["truth"]["sample_pii"]
    key = lake.read("silver_patient_xref").where(F.col("source_patient_id") == s["mrn"]).first().patient_key
    patients_before = lake.read("gold_patient_profile").count()
    deleted = pipeline.erase_patient(lake, key, vacuum_hours=0)
    assert deleted["silver_patients_pii"] == 1 and deleted["bronze_patients"] == 2   # golden record + both hospitals' rows
    for name in pipeline.SENSITIVE_TABLES + ["silver_encounters", "gold_encounters_flagged", "gold_patient_profile"]:
        df = lake.read(name)
        if "patient_key" in df.columns:
            assert df.where(F.col("patient_key") == key).count() == 0, name
        for v in _string_values(df):
            assert s["national_id"] not in re.sub(r"\D", "", v) and s["email"] not in v.lower(), name
    assert lake.read("gold_patient_profile").count() == patients_before - 1
    try:   # the version before the delete is gone with the vacuumed files
        old = lake.spark.read.format("delta").option("versionAsOf", 0).load(lake._path("silver_patients_pii"))
        assert old.where(F.col("patient_key") == key).count() == 0
    except Exception as e:  # noqa: BLE001 - Spark raises a file-not-found error, which is what we want
        assert "does not exist" in str(e) or "FileNotFound" in str(e) or "FILE_NOT_EXIST" in str(e) or "No such file" in str(e)
    assert lake.read("ops_erasure_log").where(F.col("patient_key") == key).count() == 1
