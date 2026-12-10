# P09 in an interview

## Two-minute story

"A mobile operator wanted a monthly list of customers to call before they leave. The first thing I found was that the customer
export everyone used holds *today's* plan and status. Train on that and the model looks brilliant and fails in production. So I
rebuilt every feature as of each month start from event tables (usage, tickets, payments, plan changes), and wrote a test that
recomputes June's features from a lake where nothing after June exists and checks they're identical.

Labels go in a separate table, written only once the 30-day window is over. Training splits by time, has a leakage guard, and
logs to MLflow with the Delta versions of the data. Two candidates were close on AUC, 0.88 and 0.90, but the logistic model with
balanced class weights was badly calibrated: the expected-value rule would have called 2,000 customers and lost 12,700. The
calibrated gradient boosting model calls 134 and earns 3,100. A new model becomes champion only if it beats the current champion
on the same validation months. Last month's list was backtested: 38% of the customers we called really were about to leave,
against a 3.4% base rate. When the operator launched a 5G plan, drift monitoring flagged it the same month."

## CV bullets

- Built a **point-in-time feature pipeline** (PySpark, Delta) for monthly churn snapshots; proved no future data leaks with a recompute-from-the-past test.
- Trained and tracked models with **MLflow** (time-based validation, leakage guard, data versions logged); promotion by **champion/challenger aliases** with an automatic gate.
- Chose the model on **profit, not AUC**: calibrated model +3,130 vs −12,755 for an uncalibrated one with similar AUC.
- Batch scoring with `mlflow.pyfunc.spark_udf`; **backtested** the call list (11× base-rate precision) and added **PSI drift** monitoring that caught a new product launch.

## Questions and answers

**1. What is point-in-time correctness?**
Every feature for a snapshot date uses only what was known before that date. Joining today's customer table to a June snapshot gives June rows December's plan. I build features from event tables filtered by `< as_of`, and test it by recomputing from a truncated copy of the data.

**2. How do you detect target leakage?**
Forbid known "present-day" columns, and check single-feature AUC: one column predicting the label almost perfectly is nearly always from the future (a cancel date, a status, a retention-call flag). Then look at feature importance for surprises.

**3. Why split by time, not randomly?**
The model will score next month using the past. A random split mixes months: customers from the same period are in both sets and seasonal effects leak, so validation is optimistic.

**4. Why PR AUC rather than ROC AUC?**
With a 3% positive rate, ROC AUC is dominated by the easy negatives. PR AUC and precision in the top decile reflect what the retention team experiences: of the people we call, how many were really leaving?

**5. Why does calibration matter here?**
The decision uses the probability: call if p × save rate × value > cost. If probabilities are inflated (e.g., by class weights), you call far too many people. Two models with the same ranking can produce opposite profits.

**6. How do you promote a model safely?**
Register every candidate, alias it `challenger`, re-score the current `champion` on the same validation data, promote only if the challenger is at least as good. Scoring loads `@champion`, and writes the version into every row so a rollback is just moving the alias.

**7. How do you score 10 million customers?**
`mlflow.pyfunc.spark_udf` distributes the model across executors; for Unity Catalog models on Databricks the environment is restored from the model. The model carries its own code (`code_paths`) so workers can import it.

**8. What do you monitor after deployment?**
Input drift (PSI per feature vs training), prediction drift, and — when labels arrive — real precision and recall of the calls. Drift alone doesn't mean retrain; it means look. Here the 5G launch was a new category the model had never seen.

**9. Why keep features and labels in separate tables?**
They arrive at different times and have different consumers. Features are needed on the 1st for scoring; labels 30 days later for training and backtests. In Databricks the feature table has a primary key so Feature Engineering can do point-in-time lookups.

**10. What would you add next?**
Reason codes per customer (SHAP) for the call script; an A/B holdout to measure the real save rate instead of assuming 25%; uplift modelling — call the customers the offer actually changes, not just those most likely to leave.
