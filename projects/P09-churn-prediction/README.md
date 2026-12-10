# P09 · Churn prediction: point-in-time features, MLflow and a model that pays for itself

**Level:** mid → senior (data engineer / ML engineer) · **Stack:** PySpark, Delta, scikit-learn, MLflow (tracking, registry, aliases, `spark_udf`), Unity Catalog models · **Runs on:** laptop (SQLite MLflow) and Databricks (workspace MLflow + UC registry)

A mobile operator with 2,000 customers loses about 3% of them every month. The retention team can call customers and offer a
discount, but each call costs money. They want a list on the 1st of every month: **who should we call?**

Most churn tutorials stop at "AUC 0.9". This project covers what decides whether the model is used and trusted:

| Problem | What this project does |
|---|---|
| The customer export shows *today's* plan and status | Features are rebuilt **as of each month start** from event tables; a test recomputes June from a lake where nothing after June exists and gets identical rows |
| A column that "knows" the answer | `check_leakage` refuses forbidden columns and any single feature with AUC > 0.95 |
| Random train/test split flatters the model | Split **by time**: train Apr–Aug, validate Sep–Oct, as it will be used |
| "Good AUC" but loses money | Metrics include **profit** under the business rule; calibration decides how many calls are made |
| A new model is worse than the old one | Registered as `challenger`; becomes `champion` only if it beats the champion **on the same validation months** |
| Can't reproduce a score | Every score row has `model_version`; every run logs the Delta versions of its feature and label tables |
| The world changes | PSI drift per feature; backtest of last month's calls once labels arrive |

## Architecture

```mermaid
flowchart LR
  R[landing: customers · plans · usage · tickets · payments · cancellations] --> S[silver<br>dedupe · quarantine]
  S --> F[features_customer_monthly<br>as_of snapshots, past data only]
  S --> L[labels_churn_30d<br>written 30 days later]
  F & L --> T[train.py<br>leakage guard · time split · 2 candidates]
  T --> M[(MLflow<br>runs · metrics · model + code)]
  M --> G{gate: beats champion<br>on same months?}
  G -- yes --> C[alias champion]
  G -- no --> CH[alias challenger only]
  C --> SC[score.py · spark_udf] --> GOLD[gold_churn_scores<br>call list]
  F --> D[monitor: PSI drift]
  GOLD & L --> B[monitor: backtest]
```

## Results (real run; `pytest` = 15 passed in ~100 s)

Data: 2,000 customers, 440,240 usage rows (400 duplicates and 25 negative readings removed), 646 cancellations over 11 months, monthly churn 3.1–4.6%.

**Validation on Sep–Oct (out of time), December run:**

| Model | ROC AUC | PR AUC | Lift top 10% | Brier | Calls made by the rule | Profit |
|---|---|---|---|---|---|---|
| Logistic regression (balanced) | 0.882 | 0.337 | 6.6× | 0.112 | 2,003 | **−12,755** |
| Gradient boosting | 0.896 | **0.575** | 7.3× | **0.019** | 134 | **+3,130** |
| Call everyone | | | | | 2,907 | −21,180 |

Nearly the same AUC, opposite business result: `class_weight="balanced"` pushes every probability up, so the expected-value rule calls
almost everyone. **Calibration is a business requirement here, not a detail.**

- **Champion gate:** December's model (PR AUC 0.575) beat November's champion re-scored on the same months (0.548) → promoted as v2. A deliberately weak model (tenure + contract only, PR AUC 0.06 vs 0.70) is registered as challenger and **not** promoted.
- **December call list:** 1,354 active customers scored, **25** with positive expected value (total 395).
- **Backtest of November's list** once its labels arrived: 63 called, **24 really would have left** (precision 38% vs 3.4% base rate, 11×); they were 51% of all November churners.
- **Drift in December:** `plan` PSI **2.01 (alert)**: the new `unlimited_5g` plan the model has never seen; `monthly_fee` 0.22 and `data_gb_30d` 0.14 warn. A normal month (September) has no alerts. The right response is to retrain once 5G customers have labels, not to trust the scores blindly.
- **Strongest single signals** (AUC alone, June snapshot): active days 0.84, usage trend 0.80, minutes 0.76; none over 0.95, so the leakage guard passes.

## Planted problems and the test that catches each

| Planted | Caught by |
|---|---|
| Customer export holds today's plan / status / cancel date | `test_features_do_not_see_the_future`, `test_plan_is_the_plan_on_the_snapshot_date_not_today`, `test_leakage_guard_rejects_todays_status` |
| A feature derived from the cancel date | `test_leakage_guard_catches_a_column_built_from_the_answer` |
| Customers who left before the snapshot, or joined after it | `test_only_customers_active_on_the_date_are_in_a_snapshot` |
| Labelling a month before its 30 days are over (wrong zeros) | `test_labels_exist_only_when_the_30_days_are_over` |
| Duplicate and negative usage rows | `test_bad_and_duplicate_usage_is_handled` |
| A worse model trained later | `test_a_worse_model_is_not_promoted` |
| Overconfident probabilities | `test_calibration_matters_for_the_business` |
| New plan launch | `test_drift_flags_the_new_plan_but_not_a_normal_month` |
| Rerunning a month's scoring | `test_scoring_is_repeatable_and_complete` |

## Run it

```bash
pip install pyspark==4.1.* delta-spark==4.* -r requirements.txt
cd projects/P09-churn-prediction && python -m pytest
```

On Databricks: run `sql/01_setup.sql`, upload the exports to the `landing` volume, `databricks bundle deploy -t dev`, run `churn-monthly`.
Runs go to the workspace experiment, models to Unity Catalog as `workspace.churn.churn_model` with `@champion` / `@challenger`.

## Design decisions

- **Features and labels in separate tables.** Features exist on the 1st; labels 30 days later. Scoring needs only features.
- **Snapshots, not "latest" values.** Every feature is computed relative to `as_of` from event tables. That is the whole difference between a model that works in a notebook and one that works in production.
- **The model returns a probability; the business rule decides the call.** Offer cost, save rate and customer value are parameters logged with each run.
- **Code travels with the model** (`code_paths`), so `spark_udf` and serving load it anywhere.
- **Aliases, not stages.** `champion` / `challenger` aliases; scoring always loads `@champion`, and the score row records which version that was.

## Files

`src/churn/{generate,features,train,score,monitor,pipeline,lake}.py` · `sql/01_setup.sql`, `02_reports.sql` · `deploy/` bundle · `docs/data_dictionary.md` · `INTERVIEW.md`
