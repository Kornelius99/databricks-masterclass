"""Run a lesson's .sql files on local Apache Spark (the engine under Databricks).
Usage: python tests/run_sql.py prerequisites/P01-sql-foundations
"""
import sys, pathlib
from pyspark.sql import SparkSession

spark = (SparkSession.builder.master("local[2]").appName("masterclass")
         .config("spark.sql.shuffle.partitions", "2").config("spark.ui.enabled", "false").getOrCreate())
spark.sparkContext.setLogLevel("ERROR")


def statements(path):
    text = "\n".join(l for l in pathlib.Path(path).read_text().splitlines() if not l.strip().startswith("--"))
    return [s.strip() for s in text.split(";") if s.strip()]


def run_folder(folder, show=True):
    results = []
    for f in sorted(pathlib.Path(folder).glob("*.sql")):
        for q in statements(f):
            try:
                df = spark.sql(q)
                if show and q.upper().startswith("SELECT"):
                    print(q.splitlines()[0][:70]); df.show(truncate=False)
                results.append((q, df.collect() if q.upper().startswith("SELECT") else None, None))
            except Exception as e:  # the alias-in-WHERE query fails on purpose
                print("ERROR (expected only for the alias demo):", str(e).splitlines()[0][:120])
                results.append((q, None, e))
    return results


if __name__ == "__main__":
    run_folder(sys.argv[1])
