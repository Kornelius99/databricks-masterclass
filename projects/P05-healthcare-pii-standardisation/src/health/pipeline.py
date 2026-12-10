"""Two hospitals -> one standard model, one patient key, and analytics that contain no personal data.

  bronze_patients / bronze_encounters      raw extracts as strings, + site            (restricted: contains PII)
  silver_patient_xref                      (site, source id) -> patient_key + how it was matched
  silver_patients_pii                      one golden record per patient              (restricted: PII)
  silver_quarantine                        encounters that can't be used, with a reason
  silver_encounters                        standard codes, patient_key only, no PII
  gold_encounters_flagged                  + previous discharge and 30-day readmission flag
  gold_department_monthly                  KPIs per department and month
  gold_department_monthly_public           same, with counts under 5 suppressed (safe to publish)
  gold_patient_profile                     de-identified: birth year, age band, postcode area
  ops_erasure_log                          right-to-erasure requests that were carried out (no PII stored)

patient_key = sha2(pepper || national id) — the pepper is a secret (env var locally, a secret scope on Databricks),
so nobody can rebuild the key from a national id they happen to know.
"""
from __future__ import annotations

import argparse
import os
from datetime import datetime, timezone

from pyspark.sql import DataFrame, Window
from pyspark.sql import functions as F

from health.lake import Lake, get_spark

READMIT_DAYS = 30
MIN_PUBLISHED_COUNT = 5
ICD10 = r"^[A-Z][0-9]{2}(\.[0-9A-Z]{1,4})?$"
SENSITIVE_TABLES = ["bronze_patients", "bronze_encounters", "silver_patients_pii", "silver_patient_xref"]


class PipelineError(Exception):
    pass


def pepper(dbutils=None) -> str:
    """Fail closed: no secret, no run. Never a default value in code."""
    if dbutils is not None:
        return dbutils.secrets.get("healthcare", "pii_pepper")
    value = os.environ.get("PII_PEPPER")
    if not value or len(value) < 16:
        raise PipelineError("Set PII_PEPPER (16+ chars) or use a Databricks secret scope")
    return value


def _csv(lake: Lake, path: str) -> DataFrame:
    return lake.spark.read.option("header", True).option("inferSchema", False).csv(path)


# ------------------------------------------------------------------ bronze
def load_bronze(lake: Lake, landing: str) -> None:
    pa = _csv(lake, f"{landing}/patients_site_a.csv")
    pb = _csv(lake, f"{landing}/patients_site_b.csv")
    lake.write(pa.select(F.lit("A").alias("site"), F.to_json(F.struct(*pa.columns)).alias("raw"),
                         F.col("mrn").alias("source_patient_id")), "bronze_patients")
    lake.write(pb.select(F.lit("B").alias("site"), F.to_json(F.struct(*pb.columns)).alias("raw"),
                         F.col("patient_no").alias("source_patient_id")), "bronze_patients", mode="append")
    ea = _csv(lake, f"{landing}/encounters_site_a.csv")
    eb = _csv(lake, f"{landing}/encounters_site_b.csv")
    lake.write(ea.select(F.lit("A").alias("site"), F.to_json(F.struct(*ea.columns)).alias("raw"),
                         F.col("mrn").alias("source_patient_id")), "bronze_encounters")
    lake.write(eb.select(F.lit("B").alias("site"), F.to_json(F.struct(*eb.columns)).alias("raw"),
                         F.col("patient_no").alias("source_patient_id")), "bronze_encounters", mode="append")
    lake.write(_csv(lake, f"{landing}/department_mapping.csv"), "ref_department_mapping")


# ------------------------------------------------------------------ standardise patients
def _j(col: str) -> F.Column:
    return F.get_json_object("raw", f"$.{col}")


def standard_patients(lake: Lake) -> DataFrame:
    b = lake.read("bronze_patients")
    a = b.where("site = 'A'").select(
        "site", "source_patient_id",
        F.initcap(F.trim(_j("first_name"))).alias("first_name"), F.initcap(F.trim(_j("last_name"))).alias("last_name"),
        F.to_date(_j("dob"), "yyyy-MM-dd").alias("dob"),
        F.upper(_j("gender")).alias("gender"),
        F.concat(F.lit("+971"), F.regexp_replace(F.regexp_replace(_j("phone"), r"\D", ""), "^0", "")).alias("phone"),
        F.lower(F.trim(_j("email"))).alias("email"),
        F.nullif(F.regexp_replace(_j("national_id"), r"\D", ""), F.lit("")).alias("national_id"),
        _j("postcode").alias("postcode"))
    name = F.split(_j("full_name"), ",")
    sex = F.lower(F.trim(_j("sex")))
    bb = b.where("site = 'B'").select(
        "site", "source_patient_id",
        F.initcap(F.trim(name[1])).alias("first_name"), F.initcap(F.trim(name[0])).alias("last_name"),
        F.to_date(_j("birth_date"), "dd/MM/yyyy").alias("dob"),
        F.when(sex.isin("male", "1", "m"), "M").when(sex.isin("female", "2", "f"), "F").alias("gender"),
        F.concat(F.lit("+"), F.regexp_replace(_j("mobile"), r"\D", "")).alias("phone"),
        F.lower(F.trim(_j("email"))).alias("email"),
        F.nullif(F.regexp_replace(_j("national_id"), r"\D", ""), F.lit("")).alias("national_id"),
        _j("postcode").alias("postcode"))
    return a.unionByName(bb)


def match_patients(lake: Lake, secret: str) -> dict:
    """Deterministic matching. 1) same national id. 2) no national id: same first name, last name and date of birth
    as exactly ONE record that has a national id. Anything else stays its own patient: a wrong merge is worse than a missed one."""
    p = standard_patients(lake).cache()
    with_id = p.where("national_id IS NOT NULL").select(
        F.col("national_id").alias("c_nid"), F.lower("first_name").alias("fn"), F.lower("last_name").alias("ln"),
        F.col("dob").alias("c_dob")).distinct()
    cand = (p.where("national_id IS NULL")
            .join(with_id, (F.lower("first_name") == F.col("fn")) & (F.lower("last_name") == F.col("ln")) & (F.col("dob") == F.col("c_dob")), "left")
            .groupBy("site", "source_patient_id")
            .agg(F.countDistinct("c_nid").alias("n"), F.first("c_nid", ignorenulls=True).alias("nid")))
    xref = (p.join(cand, ["site", "source_patient_id"], "left")
            .withColumn("match_method", F.when(F.col("national_id").isNotNull(), "national_id")
                                         .when(F.col("n") == 1, "name_dob").otherwise("unmatched"))
            .withColumn("_key_src", F.when(F.col("national_id").isNotNull(), F.concat(F.lit("NID:"), "national_id"))
                                     .when(F.col("n") == 1, F.concat(F.lit("NID:"), "nid"))
                                     .otherwise(F.concat(F.lit("SRC:"), "site", F.lit(":"), "source_patient_id")))
            .withColumn("patient_key", F.sha2(F.concat(F.lit(secret), F.col("_key_src")), 256)))
    lake.write(xref.select("site", "source_patient_id", "patient_key", "match_method"), "silver_patient_xref")

    # survivorship: the record with a national id first, then site A (the bigger hospital, better data entry)
    w = Window.partitionBy("patient_key").orderBy(F.col("national_id").isNull(), "site")
    golden = (xref.withColumn("_rn", F.row_number().over(w)).where("_rn = 1")
              .select("patient_key", "first_name", "last_name", "dob", "gender", "phone", "email",
                      F.coalesce("national_id", "nid").alias("national_id"), "postcode"))
    sites = xref.groupBy("patient_key").agg(F.sort_array(F.collect_set("site")).alias("sites"))
    lake.write(golden.join(sites, "patient_key"), "silver_patients_pii")
    counts = {r.match_method: r["count"] for r in lake.read("silver_patient_xref").groupBy("match_method").count().collect()}
    counts["patients"] = lake.read("silver_patients_pii").count()
    p.unpersist()
    return counts


# ------------------------------------------------------------------ standardise encounters
def standard_encounters(lake: Lake) -> dict:
    b = lake.read("bronze_encounters")
    a = b.where("site = 'A'").select(
        "site", "source_patient_id", _j("encounter_id").alias("encounter_id"),
        F.to_timestamp(_j("admit_ts"), "yyyy-MM-dd HH:mm").alias("admit_ts"),
        F.to_timestamp(_j("discharge_ts"), "yyyy-MM-dd HH:mm").alias("discharge_ts"),
        _j("dept_code").alias("source_dept"), _j("diagnosis").alias("source_dx"),
        F.expr("try_cast(get_json_object(raw, '$.cost') AS DECIMAL(12,2))").alias("cost"))
    bb = b.where("site = 'B'").select(
        "site", "source_patient_id", _j("encounter_no").alias("encounter_id"),
        F.to_timestamp(_j("admitted"), "dd/MM/yyyy HH:mm").alias("admit_ts"),
        F.to_timestamp(_j("discharged"), "dd/MM/yyyy HH:mm").alias("discharge_ts"),
        _j("ward").alias("source_dept"), _j("dx").alias("source_dx"),
        F.expr("try_cast(get_json_object(raw, '$.charge') AS DECIMAL(12,2))").alias("cost"))
    e = a.unionByName(bb).dropDuplicates(["site", "encounter_id"])
    n_raw = b.count()
    n_dupes = n_raw - e.count()

    # ICD-10: upper case, no dot -> insert the dot after 3 characters
    dx = F.regexp_replace(F.upper(F.trim("source_dx")), r"\.", "")
    e = e.withColumn("diagnosis", F.when(F.length(dx) > 3, F.concat(dx.substr(1, 3), F.lit("."), dx.substr(F.lit(4), F.length(dx))))
                                   .otherwise(dx))
    m = lake.read("ref_department_mapping").withColumnRenamed("source_code", "source_dept")
    x = lake.read("silver_patient_xref").select("site", "source_patient_id", "patient_key")
    e = e.join(m, ["site", "source_dept"], "left").join(x, ["site", "source_patient_id"], "left")
    reason = (F.when(F.col("patient_key").isNull(), "unknown_patient")
               .when(F.col("admit_ts").isNull() | F.col("discharge_ts").isNull(), "bad_timestamp")
               .when(F.col("discharge_ts") < F.col("admit_ts"), "discharge_before_admit")
               .when(F.col("department").isNull(), "unmapped_department")
               .when(~F.col("diagnosis").rlike(ICD10), "invalid_diagnosis")
               .when(F.col("cost").isNull(), "cost_not_numeric"))
    e = e.withColumn("reject_reason", reason).cache()
    bad = e.where("reject_reason IS NOT NULL").select("site", "encounter_id", "source_dept", "source_dx", "reject_reason")
    lake.write(bad, "silver_quarantine")
    good = (e.where("reject_reason IS NULL")
            .select(F.sha2(F.concat_ws(":", "site", "encounter_id"), 256).alias("encounter_key"), "site", "encounter_id",
                    "patient_key", "department", "diagnosis", "admit_ts", "discharge_ts",
                    F.round((F.col("discharge_ts").cast("long") - F.col("admit_ts").cast("long")) / 86400, 2).alias("los_days"),
                    "cost"))
    lake.write(good, "silver_encounters")
    n_bad, n_good = lake.read("silver_quarantine").count(), lake.read("silver_encounters").count()
    e.unpersist()
    if n_raw != n_bad + n_good + n_dupes:
        raise PipelineError(f"encounters: raw {n_raw} != quarantined {n_bad} + good {n_good} + duplicates {n_dupes}")
    return {"encounters_raw": n_raw, "duplicates": n_dupes, "quarantined": n_bad, "encounters": n_good}


# ------------------------------------------------------------------ gold
def build_gold(lake: Lake) -> dict:
    e = lake.read("silver_encounters")
    w = Window.partitionBy("patient_key").orderBy("admit_ts")
    f = (e.withColumn("prev_discharge_ts", F.lag("discharge_ts").over(w))
          .withColumn("prev_site", F.lag("site").over(w))
          .withColumn("days_since_discharge", F.round((F.col("admit_ts").cast("long") - F.col("prev_discharge_ts").cast("long")) / 86400, 1))
          .withColumn("is_readmission", F.coalesce(F.col("days_since_discharge") <= READMIT_DAYS, F.lit(False)))
          .withColumn("cross_site", F.col("is_readmission") & (F.col("site") != F.col("prev_site"))))
    lake.write(f, "gold_encounters_flagged")
    monthly = (lake.read("gold_encounters_flagged")
               .groupBy(F.date_format("admit_ts", "yyyy-MM").alias("month"), "department")
               .agg(F.count("*").alias("encounters"), F.countDistinct("patient_key").alias("patients"),
                    F.round(F.avg("los_days"), 2).alias("avg_los_days"),
                    F.sum(F.col("is_readmission").cast("int")).alias("readmissions"), F.sum("cost").alias("total_cost"))
               .withColumn("readmission_rate", F.round(F.col("readmissions") / F.col("encounters"), 3)))
    lake.write(monthly, "gold_department_monthly")
    small = F.col("encounters") < MIN_PUBLISHED_COUNT
    public = monthly.select("month", "department",
                            *[F.when(small, None).otherwise(F.col(c)).alias(c) for c in
                              ["encounters", "patients", "avg_los_days", "readmissions", "readmission_rate"]],
                            small.alias("suppressed"))
    lake.write(public, "gold_department_monthly_public")

    p = lake.read("silver_patients_pii")
    age = F.floor(F.months_between(F.lit("2026-12-31").cast("date"), "dob") / 12)
    prof = (p.select("patient_key", F.year("dob").alias("birth_year"),
                     F.when(age < 18, "0-17").when(age < 40, "18-39").when(age < 65, "40-64").otherwise("65+").alias("age_band"),
                     "gender", F.substring("postcode", 1, 3).alias("postcode_area"), F.size("sites").alias("n_sites"))
            .join(e.groupBy("patient_key").agg(F.count("*").alias("encounters")), "patient_key", "left")
            .fillna({"encounters": 0}))
    lake.write(prof, "gold_patient_profile")
    r = lake.read("gold_encounters_flagged").agg(F.sum(F.col("is_readmission").cast("int")).alias("r"),
                                                  F.sum(F.col("cross_site").cast("int")).alias("x")).first()
    return {"readmissions": r.r, "cross_site_readmissions": r.x}


# ------------------------------------------------------------------ right to erasure
def erase_patient(lake: Lake, patient_key: str, vacuum_hours: int = 168) -> dict:
    """Delete one patient everywhere, then VACUUM so old Delta versions can't bring them back.
    Default retention is 7 days (time travel window); a test can pass 0."""
    xref = lake.read("silver_patient_xref").where(F.col("patient_key") == patient_key).collect()
    ids = [(r.site, r.source_patient_id) for r in xref]
    deleted = {}
    for name in ["silver_patients_pii", "silver_patient_xref", "silver_encounters"]:
        dt = lake.delta(name)
        before = lake.read(name).count()
        dt.delete(F.col("patient_key") == patient_key)
        deleted[name] = before - lake.read(name).count()
    for name in ["bronze_patients", "bronze_encounters"]:
        cond = F.lit(False)
        for site, sid in ids:
            cond = cond | ((F.col("site") == site) & (F.col("source_patient_id") == sid))
        before = lake.read(name).count()
        lake.delta(name).delete(cond)
        deleted[name] = before - lake.read(name).count()
    build_gold(lake)                    # gold is rebuilt, or the monthly numbers would still include the person
    if vacuum_hours == 0:
        lake.spark.conf.set("spark.databricks.delta.retentionDurationCheck.enabled", "false")
    for name in list(deleted) + ["gold_encounters_flagged", "gold_patient_profile", "gold_department_monthly",
                                 "gold_department_monthly_public"]:
        lake.delta(name).vacuum(vacuum_hours)
    log = lake.spark.createDataFrame([(patient_key, datetime.now(timezone.utc).isoformat(), sum(deleted.values()))],
                                     "patient_key string, erased_at string, rows_deleted long")
    lake.write(log, "ops_erasure_log", mode="append")
    return deleted


def run(lake: Lake, landing: str, secret: str) -> dict:
    load_bronze(lake, landing)
    out = match_patients(lake, secret)
    out.update(standard_encounters(lake))
    out.update(build_gold(lake))
    return out


def main(argv=None) -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--landing", default="landing")
    ap.add_argument("--root", default="lakehouse")
    ap.add_argument("--catalog", help="catalog.schema on Databricks (instead of --root)")
    a = ap.parse_args(argv)
    lake = Lake(get_spark(), root=None if a.catalog else a.root, catalog=a.catalog)
    dbu = None
    if a.catalog:
        from pyspark.dbutils import DBUtils  # type: ignore  # only exists on Databricks
        dbu = DBUtils(lake.spark)
    print(run(lake, a.landing, pepper(dbu)))


if __name__ == "__main__":
    main()
