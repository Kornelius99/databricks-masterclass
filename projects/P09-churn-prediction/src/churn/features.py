"""Silver tables and point-in-time features. Every feature for snapshot `as_of` uses only data dated before `as_of`."""
from __future__ import annotations

from datetime import date

from pyspark.sql import DataFrame, Window
from pyspark.sql import functions as F

from churn.lake import Lake

FEATURES_NUM = ["tenure_days", "monthly_fee", "minutes_30d", "data_gb_30d", "usage_trend", "active_days_30d",
                "days_since_last_use", "tickets_30d", "tickets_90d", "network_tickets_90d", "failed_payments_90d"]
FEATURES_CAT = ["plan", "contract", "autopay", "region"]
FEES = {"basic": 15.0, "standard": 30.0, "premium": 55.0, "unlimited_5g": 45.0}
HORIZON_DAYS = 30
# Columns from today's customer export that must never become features: they describe the present, not the snapshot.
FORBIDDEN = {"status", "cancel_date", "plan_today"}


def build_silver(lake: Lake, landing: str) -> dict:
    r = lake.spark.read.option("header", True).option("inferSchema", False)
    usage = (r.csv(f"{landing}/usage_daily.csv")
             .select("customer_id", F.to_date("usage_date").alias("usage_date"),
                     F.col("minutes").cast("double").alias("minutes"), F.col("data_gb").cast("double").alias("data_gb")))
    is_bad = "minutes < 0 OR data_gb < 0 OR usage_date IS NULL OR minutes IS NULL OR data_gb IS NULL"
    bad = usage.where(is_bad)
    good = usage.where(f"NOT ({is_bad})")
    lake.write(bad.withColumn("reason", F.lit("negative or missing reading")), "quarantine_usage")
    lake.write(good.dropDuplicates(["customer_id", "usage_date"]), "silver_usage")
    cust = r.csv(f"{landing}/customers.csv")
    lake.write(cust.select("customer_id", F.to_date("signup_date").alias("signup_date"), "contract",
                           (F.col("autopay") == "True").alias("autopay"), "region",
                           F.col("plan").alias("plan_today"), "status", F.to_date("cancel_date").alias("cancel_date")),
               "silver_customers")
    lake.write(r.csv(f"{landing}/plans_at_signup.csv").withColumn("change_date", F.lit(None).cast("date"))
               .withColumnRenamed("plan", "new_plan")
               .unionByName(r.csv(f"{landing}/plan_changes.csv").withColumn("change_date", F.to_date("change_date"))),
               "silver_plan_history")
    lake.write(r.csv(f"{landing}/cancellations.csv").withColumn("cancel_date", F.to_date("cancel_date")), "silver_cancellations")
    lake.write(r.csv(f"{landing}/tickets.csv").withColumn("opened_date", F.to_date("opened_date")), "silver_tickets")
    lake.write(r.csv(f"{landing}/payments.csv").withColumn("due_date", F.to_date("due_date")), "silver_payments")
    return {"usage": lake.read("silver_usage").count(), "quarantined": bad.count(),
            "duplicates_removed": good.count() - lake.read("silver_usage").count()}


def _snapshots(lake: Lake, as_of: list[date]) -> DataFrame:
    """Customers who were customers on each date: signed up before it and not cancelled before it."""
    dates = lake.spark.createDataFrame([(d,) for d in as_of], "as_of date")
    canc = lake.read("silver_cancellations").select("customer_id", "cancel_date")
    return (lake.read("silver_customers").select("customer_id", "signup_date", "contract", "autopay", "region")
            .join(canc, "customer_id", "left").crossJoin(dates)
            .where("signup_date < as_of AND (cancel_date IS NULL OR cancel_date >= as_of)"))


def build_features(lake: Lake, as_of: list[date]) -> DataFrame:
    s = _snapshots(lake, as_of).select("customer_id", "as_of", "signup_date", "contract", "autopay", "region")
    k = ["customer_id", "as_of"]

    def window(col, days):
        return (F.col(col) < F.col("as_of")) & (F.col(col) >= F.date_sub("as_of", days))

    u = lake.read("silver_usage").join(s.select(*k), "customer_id").where(window("usage_date", 90))
    last30 = F.col("usage_date") >= F.date_sub("as_of", 30)
    usage = u.groupBy(*k).agg(
        F.sum(F.when(last30, F.col("minutes")).otherwise(0)).alias("minutes_30d"),
        F.sum(F.when(~last30, F.col("minutes")).otherwise(0)).alias("minutes_prev_60d"),
        F.sum(F.when(last30, F.col("data_gb")).otherwise(0)).alias("data_gb_30d"),
        F.count(F.when(last30, 1)).alias("active_days_30d"),
        F.max("usage_date").alias("last_use"))
    t = lake.read("silver_tickets").join(s.select(*k), "customer_id").where(window("opened_date", 90))
    tickets = t.groupBy(*k).agg(F.count(F.when(F.col("opened_date") >= F.date_sub("as_of", 30), 1)).alias("tickets_30d"),
                                F.count("*").alias("tickets_90d"),
                                F.count(F.when(F.col("category") == "network", 1)).alias("network_tickets_90d"))
    p = lake.read("silver_payments").join(s.select(*k), "customer_id").where(window("due_date", 90))
    pays = p.groupBy(*k).agg(F.count(F.when(F.col("result") == "failed", 1)).alias("failed_payments_90d"))
    # plan in force on the snapshot date: the latest change before it (signup plan has change_date NULL)
    ph = lake.read("silver_plan_history").join(s.select(*k), "customer_id") \
        .where(F.col("change_date").isNull() | (F.col("change_date") < F.col("as_of")))
    w = Window.partitionBy(*k).orderBy(F.col("change_date").desc_nulls_last())
    plan = ph.withColumn("rn", F.row_number().over(w)).where("rn = 1").select(*k, F.col("new_plan").alias("plan"))
    fee = F.create_map(*[x for kv in FEES.items() for x in (F.lit(kv[0]), F.lit(kv[1]))])

    return (s.join(usage, k, "left").join(tickets, k, "left").join(pays, k, "left").join(plan, k, "left")
            .fillna(0, ["minutes_30d", "minutes_prev_60d", "data_gb_30d", "active_days_30d", "tickets_30d", "tickets_90d",
                        "network_tickets_90d", "failed_payments_90d"])
            .select(*k,
                    F.datediff("as_of", "signup_date").alias("tenure_days"),
                    "plan", fee[F.col("plan")].alias("monthly_fee"), "contract",
                    F.col("autopay").cast("string").alias("autopay"), "region",
                    F.round("minutes_30d", 1).alias("minutes_30d"), F.round("data_gb_30d", 3).alias("data_gb_30d"),
                    # last 30 days vs the 60 before (1.0 = steady, 0.3 = fading); new customers have no history -> 1.0
                    F.when(F.datediff("as_of", "signup_date") < 90, F.lit(1.0))
                     .otherwise(F.round(F.col("minutes_30d") / (F.col("minutes_prev_60d") / 2 + 1), 4)).alias("usage_trend"),
                    "active_days_30d",
                    F.coalesce(F.datediff("as_of", "last_use"), F.lit(90)).alias("days_since_last_use"),
                    "tickets_30d", "tickets_90d", "network_tickets_90d", "failed_payments_90d"))


def build_labels(lake: Lake, as_of: list[date], known_until: date) -> DataFrame:
    """churned_30d = cancelled in [as_of, as_of + 30). `known_until` is the last day of complete data:
    only snapshots whose whole 30-day window is known get a label (no label is better than a wrong 0)."""
    s = _snapshots(lake, as_of).where(F.date_add("as_of", HORIZON_DAYS - 1) <= F.lit(known_until))
    return s.select("customer_id", "as_of",
                    (F.col("cancel_date").isNotNull() & (F.col("cancel_date") < F.date_add("as_of", HORIZON_DAYS)))
                    .cast("int").alias("churned_30d"))


def write_snapshots(lake: Lake, as_of: list[date], known_until: date) -> dict:
    """Features and labels are separate tables: features are reused for scoring, labels arrive 30 days later."""
    dates = ", ".join(f"DATE'{d}'" for d in as_of)
    for name, df in (("features_customer_monthly", build_features(lake, as_of)),
                     ("labels_churn_30d", build_labels(lake, as_of, known_until))):
        if lake.exists(name):
            lake.write(df, name, mode="overwrite", replace_where=f"as_of IN ({dates})")
        else:
            lake.write(df, name, partition_by="as_of")
    f, l = lake.read("features_customer_monthly"), lake.read("labels_churn_30d")
    return {"feature_rows": f.where(f"as_of IN ({dates})").count(), "label_rows": l.where(f"as_of IN ({dates})").count()}
