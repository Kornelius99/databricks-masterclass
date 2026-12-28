"""Run demo_csv_to_delta.py outside Databricks (PySpark 4 + delta-spark) to check every cell.

Unity Catalog names, volumes, dbutils and display() exist only in Databricks, so this script maps them
to local equivalents: the schema becomes a local Spark database, the volume becomes ./data.
Run: python run_locally.py
"""
import os, re, sys, shutil, tempfile
from pyspark.sql import SparkSession
from delta import configure_spark_with_delta_pip

HERE = os.path.dirname(os.path.abspath(__file__))
WORK = tempfile.mkdtemp(prefix="demo_")
os.chdir(WORK)
spark = configure_spark_with_delta_pip(
    SparkSession.builder.appName("demo-local").master("local[2]")
    .config("spark.sql.extensions", "io.delta.sql.DeltaSparkSessionExtension")
    .config("spark.sql.catalog.spark_catalog", "org.apache.spark.sql.delta.catalog.DeltaCatalog")
    .config("spark.sql.shuffle.partitions", "4")
    .config("spark.sql.sources.default", "delta")            # Databricks tables are Delta by default
    .config("spark.ui.showConsoleProgress", "false")).getOrCreate()
spark.sparkContext.setLogLevel("ERROR")

class LocalSpark:
    """Forward to the real session, rewriting the Unity Catalog statements."""
    def __getattr__(self, name):
        return getattr(spark, name)
    def sql(self, q):
        if re.match(r"\s*CREATE VOLUME", q, re.I):
            return None
        q = q.replace("workspace.shopflow_demo", "shopflow_demo")
        q = re.sub(r"CREATE SCHEMA", "CREATE DATABASE", q)
        return spark.sql(q)

class FS:
    @staticmethod
    def ls(path):
        return [(f, os.path.getsize(os.path.join(path, f))) for f in sorted(os.listdir(path))]
class DBUtils:
    fs = FS()

def display(x):
    if hasattr(x, "show"):
        x.show(20, truncate=False)
    else:
        for row in x:
            print(row)

src = open(os.path.join(HERE, "demo_csv_to_delta.py")).read()
cells = src.split("# COMMAND ----------")
ns = {"spark": LocalSpark(), "dbutils": DBUtils(), "display": display}
for i, cell in enumerate(cells):
    body = cell.replace("# Databricks notebook source", "").strip()
    if not body or body.startswith("# MAGIC %md"):
        continue
    if body.startswith("# MAGIC %sql"):
        sql = "\n".join(l.replace("# MAGIC", "", 1) for l in body.splitlines()[1:])
        print(f"\n--- cell {i} (SQL)\n{sql.strip()}")
        display(spark.sql(sql))
        continue
    body = body.replace('RAW_PATH = f"/Volumes/{CATALOG}/{SCHEMA}/{VOLUME}"', f'RAW_PATH = {os.path.join(HERE, "data")!r}')
    print(f"\n--- cell {i} (Python)")
    exec(compile(body, f"cell{i}", "exec"), ns)

shutil.rmtree(WORK, ignore_errors=True)
print("\nALL CELLS RAN")
