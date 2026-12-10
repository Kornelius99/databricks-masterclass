"""D02: The same lakehouse on Azure, AWS and Google Cloud

Every runnable example from the video, in order. Run it with:  python lesson.py
"""

# ---- Setup ------------------------------------------------------------
from pyspark.sql import SparkSession, functions as F
from delta import configure_spark_with_delta_pip

# Local Spark with Delta Lake. On Databricks, delete this block: `spark` already exists.
builder = (SparkSession.builder.master("local[*]").appName("lakehouse-lab")
           .config("spark.ui.showConsoleProgress", "false")
           .config("spark.sql.extensions", "io.delta.sql.DeltaSparkSessionExtension")
           .config("spark.sql.catalog.spark_catalog", "org.apache.spark.sql.delta.catalog.DeltaCatalog"))
spark = configure_spark_with_delta_pip(builder).getOrCreate()
spark.sparkContext.setLogLevel("ERROR")
import shutil, os, json
shutil.rmtree("lake", ignore_errors=True); os.makedirs("lake/raw/orders")
rows = [(1, "UK", 50.0), (2, "India", 75.5), (2, "India", 75.5), (3, "USA", 120.0), (4, "Spain", -10.0), (5, "Singapore", 64.0)]
with open("lake/raw/orders/part-0001.json", "w") as f:
    for o, c, a in rows: f.write(json.dumps({"order_id": o, "country": c, "amount": a}) + "\n")

# ---- Connect storage once, in Unity Catalog ----------------------------
# Shown in the video, not run here (needs a real cloud workspace):
# -- Azure: managed identity (access connector)
# CREATE EXTERNAL LOCATION raw_azure
#   URL 'abfss://raw@lakehouselab.dfs.core.windows.net/'
#   WITH (STORAGE CREDENTIAL azure_access_connector);
#
# -- AWS: IAM role
# CREATE EXTERNAL LOCATION raw_aws
#   URL 's3://lakehouselab-raw/' WITH (STORAGE CREDENTIAL aws_iam_role);
#
# -- Google Cloud: service account
# CREATE EXTERNAL LOCATION raw_gcp
#   URL 'gs://lakehouselab-raw/' WITH (STORAGE CREDENTIAL gcp_service_account);
#
# GRANT READ FILES ON EXTERNAL LOCATION raw_aws TO `data_engineers`;

# ---- One pipeline, any cloud -------------------------------------------
import os
LAKE_ROOT = os.environ.get("LAKE_ROOT", "lake")

def bronze_to_silver(root):
    raw = spark.read.json(f"{root}/raw/orders")
    silver = raw.dropDuplicates(["order_id"]).filter("amount > 0")
    silver.write.format("delta").mode("overwrite").save(f"{root}/silver/orders")
    return raw.count(), silver.count()

print("raw rows, silver rows:", bronze_to_silver(LAKE_ROOT))

# ---- Run it twice: same answer -----------------------------------------
print("raw rows, silver rows:", bronze_to_silver(LAKE_ROOT))
spark.read.format("delta").load(f"{LAKE_ROOT}/silver/orders").orderBy("order_id").show()

# ---- Only the root changes ---------------------------------------------
roots = {
    "azure": "abfss://lake@lakehouselab.dfs.core.windows.net",
    "aws":   "s3://lakehouselab-lake",
    "gcp":   "gs://lakehouselab-lake",
    "local": LAKE_ROOT,
}
for cloud, root in roots.items():
    print(f"{cloud:6} {root}/silver/orders")
