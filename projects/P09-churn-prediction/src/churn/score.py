"""Batch scoring with the champion model, and the call list the retention team works from."""
from __future__ import annotations

from datetime import date

import mlflow
from pyspark.sql import Window
from pyspark.sql import functions as F

from churn.features import FEATURES_CAT, FEATURES_NUM
from churn.lake import Lake
from churn.train import MODEL_NAME, MONTHS_VALUE, OFFER_COST, SAVE_RATE


def score(lake: Lake, as_of: date, model_name: str = MODEL_NAME, alias: str = "champion") -> dict:
    """Scores every active customer on `as_of` with the model behind the alias. Rerunning replaces that day only."""
    mv = mlflow.MlflowClient().get_model_version_by_alias(model_name, alias)
    predict = mlflow.pyfunc.spark_udf(lake.spark, f"models:/{model_name}/{mv.version}", result_type="double",
                                      env_manager="local")       # on Databricks the job's environment = the model's
    f = lake.read("features_customer_monthly").where(F.col("as_of") == F.lit(as_of))
    f = f.select("customer_id", "as_of", *[F.col(c).cast("double") for c in FEATURES_NUM], *FEATURES_CAT)
    p = F.col("churn_probability")
    ev = p * SAVE_RATE * F.col("monthly_fee") * MONTHS_VALUE - OFFER_COST
    scored = (f.withColumn("churn_probability", F.round(predict(F.struct(*FEATURES_NUM, *FEATURES_CAT)), 5))
              .withColumn("expected_value", F.round(ev, 2))
              .withColumn("risk_rank", F.row_number().over(Window.partitionBy("as_of").orderBy(p.desc(), "customer_id")))
              .withColumn("risk_band", F.when(p >= 0.3, "high").when(p >= 0.1, "medium").otherwise("low"))
              .withColumn("call", F.col("expected_value") > 0)
              .withColumn("model_version", F.lit(int(mv.version)))
              .withColumn("scored_at", F.current_timestamp())
              .select("customer_id", "as_of", "churn_probability", "risk_rank", "risk_band", "expected_value", "call",
                      "model_version", "plan", "monthly_fee", "contract", "tickets_30d", "usage_trend", "scored_at"))
    lake.write(scored, "gold_churn_scores", mode="overwrite", replace_where=f"as_of = DATE'{as_of}'")
    out = lake.read("gold_churn_scores").where(F.col("as_of") == F.lit(as_of))
    return {"scored": out.count(), "to_call": out.where("call").count(), "model_version": int(mv.version),
            "expected_value_of_calls": float(out.where("call").agg(F.sum("expected_value")).first()[0] or 0)}
