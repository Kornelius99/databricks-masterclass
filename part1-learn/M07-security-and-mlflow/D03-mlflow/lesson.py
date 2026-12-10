"""D03: MLflow for data engineers

Every runnable example from the video, in order. Run it with:  python lesson.py
"""

# ---- Setup ------------------------------------------------------------
import os, shutil, warnings, logging
warnings.filterwarnings("ignore"); logging.getLogger("mlflow").setLevel(logging.ERROR)
os.environ.update(MLFLOW_DISABLE_TELEMETRY="true", DO_NOT_TRACK="true", MLFLOW_DISABLE_AGENT_HINT="1")
for p in ["mlruns", "mlartifacts"]: shutil.rmtree(p, ignore_errors=True)
if os.path.exists("mlflow.db"): os.remove("mlflow.db")
from pyspark.sql import SparkSession, functions as F
from delta import configure_spark_with_delta_pip

# Local Spark with Delta Lake. On Databricks, delete this block: `spark` already exists.
builder = (SparkSession.builder.master("local[*]").appName("lakehouse-lab")
           .config("spark.ui.showConsoleProgress", "false")
           .config("spark.sql.extensions", "io.delta.sql.DeltaSparkSessionExtension")
           .config("spark.sql.catalog.spark_catalog", "org.apache.spark.sql.delta.catalog.DeltaCatalog"))
spark = configure_spark_with_delta_pip(builder).getOrCreate()
spark.sparkContext.setLogLevel("ERROR")
shutil.rmtree("gold", ignore_errors=True)
import numpy as np, pandas as pd, mlflow, mlflow.sklearn
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.metrics import roc_auc_score
rng = np.random.default_rng(7); n = 5000
df = pd.DataFrame({"customer_id": np.arange(100001, 100001 + n), "tenure_months": rng.integers(1, 60, n),
    "monthly_bill": rng.normal(45, 15, n).round(2).clip(10), "support_calls_90d": rng.poisson(1.2, n),
    "data_gb_30d": rng.gamma(2, 6, n).round(1)})
logit = -1.2 - 0.05*df.tenure_months + 0.02*(df.monthly_bill-45) + 0.55*df.support_calls_90d - 0.03*df.data_gb_30d
df["churned"] = (rng.random(n) < 1/(1+np.exp(-logit))).astype(int)
train = df.sample(frac=0.8, random_state=1); test = df.drop(train.index)
FEATURES = ["tenure_months", "monthly_bill", "support_calls_90d", "data_gb_30d"]
mlflow.set_tracking_uri("sqlite:///mlflow.db")

# ---- The data ----------------------------------------------------------
print(df.shape, "churn rate:", round(df.churned.mean(), 3))
print(df.head(3).to_string(index=False))

# ---- Track two experiments ---------------------------------------------
mlflow.set_experiment("churn")
for name, cols in [("baseline", ["tenure_months"]), ("all_features", FEATURES)]:
    with mlflow.start_run(run_name=name):
        model = make_pipeline(StandardScaler(), LogisticRegression()).fit(train[cols], train.churned)
        auc = roc_auc_score(test.churned, model.predict_proba(test[cols])[:, 1])
        mlflow.log_param("features", ",".join(cols))
        mlflow.log_metric("test_auc", round(auc, 3))
        mlflow.sklearn.log_model(model, name="model", input_example=train[cols].head(3),
                                 registered_model_name="churn_model")
print("logged 2 runs")

# ---- Compare runs ------------------------------------------------------
runs = mlflow.search_runs(order_by=["metrics.test_auc DESC"])
runs["n_features"] = runs["params.features"].str.split(",").str.len()
print(runs[["tags.mlflow.runName", "n_features", "metrics.test_auc"]].to_string(index=False))

# ---- Register the winner -----------------------------------------------
from mlflow import MlflowClient
client = MlflowClient()
for v in client.search_model_versions("name='churn_model'"):
    print("version", v.version, "from run", client.get_run(v.run_id).info.run_name)
client.set_registered_model_alias("churn_model", "champion", "2")
print("champion ->", client.get_model_version_by_alias("churn_model", "champion").version)

# ---- Batch scoring: the trap -------------------------------------------
model = mlflow.pyfunc.load_model("models:/churn_model@champion")
pred = model.predict(test[FEATURES])
print(pd.Series(pred).value_counts().to_string())
print("actual churners in test:", int(test.churned.sum()))

# ---- Fix: log a model that returns a risk score ------------------------
best = make_pipeline(StandardScaler(), LogisticRegression()).fit(train[FEATURES], train.churned)
with mlflow.start_run(run_name="all_features_proba"):
    mlflow.sklearn.log_model(best, name="model", input_example=train[FEATURES].head(3),
                             pyfunc_predict_fn="predict_proba", registered_model_name="churn_model")
client.set_registered_model_alias("churn_model", "champion", "3")
print(mlflow.pyfunc.load_model("models:/churn_model@champion").predict(test[FEATURES].head(3)))

# ---- Score with Spark, write to gold -----------------------------------
score = mlflow.pyfunc.spark_udf(spark, "models:/churn_model@champion", result_type="array<double>")
customers = spark.createDataFrame(test[["customer_id"] + FEATURES])
scored = (customers.withColumn("churn_risk", F.round(score(*FEATURES)[1], 3))
                   .withColumn("model_version", F.lit(3)))
scored.write.format("delta").mode("overwrite").save("gold/churn_scores")
spark.read.format("delta").load("gold/churn_scores").orderBy(F.desc("churn_risk")) \
     .select("customer_id", "support_calls_90d", "tenure_months", "churn_risk").show(5)

# ---- What the retention team gets --------------------------------------
g = spark.read.format("delta").load("gold/churn_scores")
bands = F.when(F.col("churn_risk") >= 0.3, "high").when(F.col("churn_risk") >= 0.15, "medium").otherwise("low")
g.groupBy(bands.alias("risk_band")).count().orderBy("count").show()
