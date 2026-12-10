"""Is the model still looking at the world it was trained on, and did last month's predictions come true?"""
from __future__ import annotations

from datetime import date

import numpy as np
import pandas as pd
from pyspark.sql import functions as F

from churn.features import FEATURES_CAT, FEATURES_NUM
from churn.lake import Lake

PSI_WARN, PSI_ALERT = 0.1, 0.25


def psi(expected: pd.Series, actual: pd.Series, bins: int = 10) -> float:
    """Population stability index. Numeric: deciles of the training data. Categorical: share per value."""
    eps = 1e-4
    if pd.api.types.is_numeric_dtype(expected):
        edges = np.unique(np.quantile(expected.dropna(), np.linspace(0, 1, bins + 1)))
        edges[0], edges[-1] = -np.inf, np.inf
        e = pd.cut(expected, edges).value_counts(normalize=True, sort=False)
        a = pd.cut(actual, edges).value_counts(normalize=True, sort=False)
    else:
        e, a = expected.value_counts(normalize=True), actual.value_counts(normalize=True)
        e, a = e.align(a, fill_value=0)
    e, a = e.clip(lower=eps), a.clip(lower=eps)
    return float(((a - e) * np.log(a / e)).sum())


def feature_drift(lake: Lake, train_dates: list[date], as_of: date) -> pd.DataFrame:
    f = lake.read("features_customer_monthly")
    dates = ", ".join(f"DATE'{d}'" for d in train_dates)
    base = f.where(f"as_of IN ({dates})").toPandas()
    now = f.where(F.col("as_of") == F.lit(as_of)).toPandas()
    rows = [(str(as_of), c, round(psi(base[c].astype(float) if c in FEATURES_NUM else base[c],
                                      now[c].astype(float) if c in FEATURES_NUM else now[c]), 4))
            for c in FEATURES_NUM + FEATURES_CAT]
    out = pd.DataFrame(rows, columns=["as_of", "feature", "psi"])
    out["status"] = np.select([out.psi >= PSI_ALERT, out.psi >= PSI_WARN], ["alert", "warn"], "ok")
    lake.write(lake.spark.createDataFrame(out).withColumn("as_of", F.to_date("as_of")), "ops_feature_drift",
               mode="overwrite", replace_where=f"as_of = DATE'{as_of}'")
    return out.sort_values("psi", ascending=False).reset_index(drop=True)


def backtest(lake: Lake, as_of: date) -> dict:
    """When the 30 days after a scoring run are over: how many of the customers we called would really have left?"""
    s = lake.read("gold_churn_scores").where(F.col("as_of") == F.lit(as_of))
    j = s.join(lake.read("labels_churn_30d"), ["customer_id", "as_of"])
    if j.count() == 0:
        return {"as_of": str(as_of), "status": "labels not known yet"}
    called = j.where("call")
    r = j.agg(F.sum("churned_30d").alias("churned"), F.count("*").alias("customers")).first()
    c = called.agg(F.count("*").alias("n"), F.sum("churned_30d").alias("hit")).first()
    res = {"as_of": str(as_of), "customers": r.customers, "churned": int(r.churned), "called": c.n, "called_and_churned": int(c.hit or 0),
           "precision_called": round((c.hit or 0) / c.n, 4) if c.n else None,
           "recall_called": round((c.hit or 0) / r.churned, 4) if r.churned else None,
           "base_rate": round(r.churned / r.customers, 4)}
    lake.write(lake.spark.createDataFrame([res]), "ops_model_performance", mode="append")
    return res
