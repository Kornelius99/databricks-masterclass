"""Train, check, log and register the churn model; promote it only if it beats the current champion.

Split by time, never at random: train on older snapshots, validate on the newest labelled ones, as it will be used."""
from __future__ import annotations

import json
import os
from datetime import date

os.environ.setdefault("MLFLOW_DISABLE_TELEMETRY", "true")
os.environ.setdefault("DO_NOT_TRACK", "true")

import mlflow                                                  # noqa: E402
import numpy as np                                             # noqa: E402
import pandas as pd                                            # noqa: E402
from mlflow.models import infer_signature                      # noqa: E402
from sklearn.compose import ColumnTransformer                  # noqa: E402
from sklearn.ensemble import HistGradientBoostingClassifier    # noqa: E402
from sklearn.linear_model import LogisticRegression            # noqa: E402
from sklearn.metrics import average_precision_score, brier_score_loss, roc_auc_score  # noqa: E402
from sklearn.pipeline import Pipeline                          # noqa: E402
from sklearn.preprocessing import OneHotEncoder, StandardScaler  # noqa: E402

from churn.features import FEATURES_CAT, FEATURES_NUM, FORBIDDEN  # noqa: E402
from churn.lake import Lake                                       # noqa: E402

MODEL_NAME = "churn_model"
LABEL = "churned_30d"
# Business assumptions, agreed with the retention team (see README): a call + offer costs 10, a saved customer is worth
# 12 months of their fee, and an offer saves 25% of the customers who would have left.
OFFER_COST, SAVE_RATE, MONTHS_VALUE = 10.0, 0.25, 12


class LeakageError(Exception):
    pass


class ChurnModel(mlflow.pyfunc.PythonModel):
    """Returns the churn probability, not a 0/1 class: the business decides the cut-off, not the model."""

    def __init__(self, pipe):
        self.pipe = pipe

    def predict(self, context, model_input, params=None):
        return pd.Series(self.pipe.predict_proba(model_input[FEATURES_NUM + FEATURES_CAT])[:, 1], name="churn_probability")


def training_frame(lake: Lake, as_of: list[date]) -> pd.DataFrame:
    dates = ", ".join(f"DATE'{d}'" for d in as_of)
    f = lake.read("features_customer_monthly").where(f"as_of IN ({dates})")
    df = f.join(lake.read("labels_churn_30d"), ["customer_id", "as_of"]).toPandas()
    return df.astype({c: "float64" for c in FEATURES_NUM})     # one numeric type: no int/float schema surprises at scoring


def check_leakage(df: pd.DataFrame, features: list[str], label: str = LABEL, max_auc: float = 0.95) -> None:
    """A single column that predicts the label almost perfectly is nearly always information from the future."""
    bad = sorted(set(features) & FORBIDDEN)
    if bad:
        raise LeakageError(f"forbidden columns used as features: {bad}")
    for c in features:
        x = df[c]
        if not pd.api.types.is_numeric_dtype(x):
            x = x.map(df.groupby(c)[label].mean())             # target rate per category
        auc = roc_auc_score(df[label], x.fillna(0))
        if max(auc, 1 - auc) > max_auc:
            raise LeakageError(f"{c} alone predicts {label} with AUC {max(auc, 1 - auc):.3f}: is it known on the snapshot date?")


def candidates(seed: int = 7) -> dict:
    pre_lin = ColumnTransformer([("num", StandardScaler(), FEATURES_NUM),
                                 ("cat", OneHotEncoder(handle_unknown="ignore"), FEATURES_CAT)])
    pre_tree = ColumnTransformer([("num", "passthrough", FEATURES_NUM),
                                  ("cat", OneHotEncoder(handle_unknown="ignore", sparse_output=False), FEATURES_CAT)])
    return {
        "logistic": Pipeline([("pre", pre_lin), ("clf", LogisticRegression(max_iter=2000, class_weight="balanced"))]),
        "gbm": Pipeline([("pre", pre_tree), ("clf", HistGradientBoostingClassifier(
            max_iter=200, learning_rate=0.05, max_leaf_nodes=15, min_samples_leaf=40, l2_regularization=1.0, random_state=seed))]),
    }


def evaluate(y: np.ndarray, p: np.ndarray, fee: np.ndarray) -> dict:
    order = np.argsort(-p)
    top = order[: max(1, len(p) // 10)]
    ev = p * SAVE_RATE * fee * MONTHS_VALUE - OFFER_COST       # expected value of calling each customer
    call = ev > 0
    realised = (y * SAVE_RATE * fee * MONTHS_VALUE - OFFER_COST)
    return {"roc_auc": roc_auc_score(y, p), "pr_auc": average_precision_score(y, p), "brier": brier_score_loss(y, p),
            "base_rate": float(y.mean()), "precision_top10": float(y[top].mean()), "lift_top10": float(y[top].mean() / y.mean()),
            "recall_top10": float(y[top].sum() / y.sum()), "customers_called": int(call.sum()),
            "profit_policy": float(realised[call].sum()), "profit_call_all": float(realised.sum()),
            "profit_top10": float(realised[top].sum())}


def _gate(client, name: str, val: pd.DataFrame, challenger_pr_auc: float) -> tuple[bool, float | None]:
    """Score the current champion on THIS validation set: comparing metrics from different months is meaningless."""
    try:
        champ = client.get_model_version_by_alias(name, "champion")
    except mlflow.exceptions.MlflowException:
        return True, None
    p = mlflow.pyfunc.load_model(f"models:/{name}/{champ.version}").predict(val).to_numpy()
    champ_pr = average_precision_score(val[LABEL], p)
    return challenger_pr_auc >= champ_pr, champ_pr


def train(lake: Lake, train_dates: list[date], valid_dates: list[date], tracking_uri: str, model_name: str = MODEL_NAME,
          experiment: str = "churn", only: list[str] | None = None, features: list[str] | None = None) -> dict:
    mlflow.set_tracking_uri(tracking_uri)
    if tracking_uri.startswith("databricks"):
        mlflow.set_registry_uri("databricks-uc")
    client = mlflow.MlflowClient()
    if tracking_uri.startswith("sqlite:///") and client.get_experiment_by_name(experiment) is None:
        # local runs: keep model files next to the tracking database, not in the current directory
        root = os.path.join(os.path.dirname(os.path.abspath(tracking_uri[len("sqlite:///"):])), "mlartifacts")
        client.create_experiment(experiment, artifact_location=f"file://{root}")
    mlflow.set_experiment(experiment)
    tr, va = training_frame(lake, train_dates), training_frame(lake, valid_dates)
    feats = features or FEATURES_NUM + FEATURES_CAT
    check_leakage(tr, feats)
    data_version = {t: lake.delta(t).history(1).select("version").first()[0]
                    for t in ("features_customer_monthly", "labels_churn_30d")}

    results = {}
    for name, pipe in candidates().items():
        if only and name not in only:
            continue
        if features:                                            # used by tests to build a deliberately weak model
            num, cat = [f for f in features if f in FEATURES_NUM], [f for f in features if f in FEATURES_CAT]
            pipe.set_params(pre__transformers=[(n, t, num if n == "num" else cat) for n, t, _ in pipe.named_steps["pre"].transformers])
        with mlflow.start_run(run_name=name) as run:
            pipe.fit(tr[FEATURES_NUM + FEATURES_CAT], tr[LABEL])
            model = ChurnModel(pipe)
            p = model.predict(None, va).to_numpy()
            m = evaluate(va[LABEL].to_numpy(), p, va["monthly_fee"].to_numpy())
            mlflow.log_params({"model": name, "train_from": str(min(train_dates)), "train_to": str(max(train_dates)),
                               "valid": ",".join(map(str, valid_dates)), "train_rows": len(tr), "valid_rows": len(va),
                               "features": ",".join(feats), "offer_cost": OFFER_COST, "save_rate": SAVE_RATE,
                               **{f"data_version_{k}": v for k, v in data_version.items()}})
            mlflow.log_metrics(m)
            mlflow.log_dict({"train_label_rate": float(tr[LABEL].mean()), "valid_label_rate": float(va[LABEL].mean())}, "data_summary.json")
            example = va[FEATURES_NUM + FEATURES_CAT].head(5)
            # code_paths: the model carries the `churn` package, so it loads on any worker or serving endpoint
            mlflow.pyfunc.log_model(name="model", python_model=model, input_example=example,
                                    code_paths=[os.path.dirname(os.path.abspath(__file__))],
                                    signature=infer_signature(example, model.predict(None, example)))
            results[name] = {"run_id": run.info.run_id, **m}

    best = max(results, key=lambda k: results[k]["pr_auc"])
    mv = mlflow.register_model(f"runs:/{results[best]['run_id']}/model", model_name)
    client.set_registered_model_alias(model_name, "challenger", mv.version)
    promote, champ_pr = _gate(client, model_name, va, results[best]["pr_auc"])
    if promote:
        client.set_registered_model_alias(model_name, "champion", mv.version)
    client.set_model_version_tag(model_name, mv.version, "gate", json.dumps(
        {"challenger_pr_auc": round(results[best]["pr_auc"], 4), "champion_pr_auc": champ_pr and round(champ_pr, 4), "promoted": promote}))
    return {"best": best, "version": int(mv.version), "promoted": promote, "champion_pr_auc_before": champ_pr, "results": results}
