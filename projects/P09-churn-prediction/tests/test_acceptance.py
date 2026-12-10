"""Acceptance tests: the features don't see the future, the model is useful and safe to promote, scoring is repeatable."""
from datetime import date

import mlflow
import numpy as np
import pandas as pd
import pytest
from pyspark.sql import functions as F

from churn import features, monitor, score, train
from churn.lake import Lake

JUN, NOV, DEC = date(2026, 6, 1), date(2026, 11, 1), date(2026, 12, 1)


def feats(lake, d):
    return lake.read("features_customer_monthly").where(F.col("as_of") == F.lit(d))


# ---------------------------------------------------------------- data
def test_bad_and_duplicate_usage_is_handled(built):
    s = built["dec"]["silver"]
    assert s["quarantined"] == built["truth"]["bad_usage"] == 25
    assert s["duplicates_removed"] == built["truth"]["duplicate_usage"] == 400
    assert built["lake"].read("silver_usage").groupBy("customer_id", "usage_date").count().where("count > 1").count() == 0


def test_features_do_not_see_the_future(built, tmp_path):
    """Recompute June's features from a lake where nothing after 1 June exists: they must be identical."""
    lake = built["lake"]
    past = Lake(lake.spark, root=str(tmp_path / "past"))
    cut = {"silver_usage": "usage_date", "silver_tickets": "opened_date", "silver_payments": "due_date",
           "silver_cancellations": "cancel_date", "silver_plan_history": "change_date"}
    for t, c in cut.items():
        past.write(lake.read(t).where(F.col(c).isNull() | (F.col(c) < F.lit(JUN))), t)
    past.write(lake.read("silver_customers").withColumn("status", F.lit("unknown")).withColumn("cancel_date", F.lit(None).cast("date")),
               "silver_customers")
    now, then = feats(lake, JUN), features.build_features(past, [JUN])
    assert now.count() == then.count() > 1000
    assert now.exceptAll(then).count() == 0 and then.exceptAll(now).count() == 0


def test_plan_is_the_plan_on_the_snapshot_date_not_today(built):
    lake = built["lake"]
    assert feats(lake, JUN).where("plan = 'unlimited_5g'").count() == 0                 # launched in November
    assert feats(lake, DEC).where("plan = 'unlimited_5g'").count() > 200
    today = lake.read("silver_customers").select("customer_id", "plan_today")
    differs = feats(lake, JUN).join(today, "customer_id").where("plan <> plan_today").count()
    assert differs > 100                                                                 # today's export would be wrong for June


def test_only_customers_active_on_the_date_are_in_a_snapshot(built):
    lake = built["lake"]
    gone = (feats(lake, JUN).join(lake.read("silver_cancellations"), "customer_id")
            .where("cancel_date < as_of").count())
    assert gone == 0
    late = feats(lake, JUN).join(lake.read("silver_customers"), "customer_id").where("signup_date >= as_of").count()
    assert late == 0


def test_labels_exist_only_when_the_30_days_are_over(built):
    l = built["lake"].read("labels_churn_30d")
    assert l.where(F.col("as_of") == F.lit(DEC)).count() == 0
    nov = l.where(F.col("as_of") == F.lit(NOV)).agg(F.sum("churned_30d"), F.count("*")).first()
    assert nov[1] == feats(built["lake"], NOV).count() and 0.02 < nov[0] / nov[1] < 0.06


# ---------------------------------------------------------------- leakage
def test_leakage_guard_rejects_todays_status(built):
    df = train.training_frame(built["lake"], [JUN])
    with pytest.raises(train.LeakageError, match="forbidden"):
        train.check_leakage(df, train.FEATURES_NUM + ["status"])


def test_leakage_guard_catches_a_column_built_from_the_answer(built):
    lake = built["lake"]
    df = train.training_frame(lake, [JUN]).merge(
        lake.read("silver_cancellations").select("customer_id", "cancel_date").toPandas(), on="customer_id", how="left")
    df["days_to_cancel"] = (pd.to_datetime(df.cancel_date) - pd.to_datetime(df.as_of)).dt.days.fillna(999)
    with pytest.raises(train.LeakageError, match="days_to_cancel alone"):
        train.check_leakage(df, ["tenure_days", "days_to_cancel"])
    train.check_leakage(df, train.FEATURES_NUM + train.FEATURES_CAT)                     # the real features pass


# ---------------------------------------------------------------- model
def test_split_is_by_time(built):
    run = mlflow.get_run(built["dec"]["train"]["results"]["gbm"]["run_id"])
    assert run.data.params["train_to"] < min(run.data.params["valid"].split(","))


def test_model_is_useful(built):
    m = built["dec"]["train"]["results"]["gbm"]
    assert m["roc_auc"] > 0.85 and m["pr_auc"] > 0.4
    assert m["lift_top10"] > 5                    # top 10% hold over 5x the base rate of churners


def test_calibration_matters_for_the_business(built):
    r = built["dec"]["train"]["results"]
    assert r["gbm"]["profit_policy"] > 0 > r["gbm"]["profit_call_all"]
    assert r["logistic"]["customers_called"] > 5 * r["gbm"]["customers_called"]       # balanced weights inflate probabilities
    assert r["logistic"]["profit_policy"] < 0 < r["gbm"]["profit_policy"]


def test_registered_model_has_signature_lineage_and_gate(built):
    c = mlflow.MlflowClient()
    v = c.get_model_version_by_alias(train.MODEL_NAME, "champion")
    assert "gate" in v.tags
    run = c.get_run(v.run_id)
    assert {"data_version_features_customer_monthly", "data_version_labels_churn_30d"} <= set(run.data.params)
    model = mlflow.pyfunc.load_model(f"models:/{train.MODEL_NAME}@champion")
    assert model.metadata.get_input_schema() is not None
    p = model.predict(train.training_frame(built["lake"], [NOV]).head(50))
    assert ((p >= 0) & (p <= 1)).all()


def test_a_worse_model_is_not_promoted(built):
    c = mlflow.MlflowClient()
    before = c.get_model_version_by_alias(train.MODEL_NAME, "champion").version
    r = train.train(built["lake"], [date(2026, m, 1) for m in range(4, 9)], [date(2026, 9, 1), date(2026, 10, 1)],
                    built["uri"], only=["logistic"], features=["tenure_days", "contract"])
    assert r["promoted"] is False and r["results"]["logistic"]["pr_auc"] < r["champion_pr_auc_before"]
    assert c.get_model_version_by_alias(train.MODEL_NAME, "champion").version == before
    assert int(c.get_model_version_by_alias(train.MODEL_NAME, "challenger").version) == r["version"]


# ---------------------------------------------------------------- scoring and monitoring
def test_scoring_is_repeatable_and_complete(built):
    lake = built["lake"]
    first = lake.read("gold_churn_scores").where(F.col("as_of") == F.lit(DEC)).select("customer_id", "churn_probability")
    rows = first.collect()
    score.score(lake, DEC)
    again = lake.read("gold_churn_scores").where(F.col("as_of") == F.lit(DEC))
    assert again.count() == len(rows) == feats(lake, DEC).count()
    assert again.select("customer_id", "churn_probability").exceptAll(lake.spark.createDataFrame(rows)).count() == 0
    assert again.where("call <> (expected_value > 0)").count() == 0
    assert lake.read("gold_churn_scores").where(F.col("as_of") == F.lit(NOV)).count() > 0   # other months untouched


def test_backtest_last_months_calls(built):
    b = built["backtest_nov"]
    assert b["called"] > 0 and b["precision_called"] > 5 * b["base_rate"]


def test_drift_flags_the_new_plan_but_not_a_normal_month(built):
    lake = built["lake"]
    dec = monitor.feature_drift(lake, [date(2026, m, 1) for m in range(4, 9)], DEC).set_index("feature")
    assert dec.loc["plan", "status"] == "alert" and dec.loc["monthly_fee", "status"] != "ok"
    sep = monitor.feature_drift(lake, [date(2026, m, 1) for m in range(4, 9)], date(2026, 9, 1))
    assert (sep.status == "alert").sum() == 0
