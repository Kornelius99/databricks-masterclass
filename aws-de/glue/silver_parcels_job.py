"""AWS Glue job (Glue 6, Spark 4.1): bronze parcels to silver parcels.

On AWS:   create a Glue Spark job, upload this file, and pass the arguments as job parameters with s3:// paths:
          --source s3://bucket/bronze/parcels --target s3://bucket/silver/parcels --quarantine s3://bucket/quarantine/parcels
Locally:  python silver_parcels_job.py --source DIR --target DIR --quarantine DIR
"""
import argparse
from pyspark.sql import SparkSession, Window, functions as F, types as T

SCHEMA = T.StructType([T.StructField(n, t) for n, t in [
    ("parcel_id", T.StringType()), ("customer_id", T.StringType()), ("depot_id", T.StringType()),
    ("booked_at", T.TimestampType()), ("weight_kg", T.DoubleType()), ("price_gbp", T.DecimalType(10, 2)),
    ("status", T.StringType()), ("updated_at", T.TimestampType()), ("service_level", T.StringType()), ("dt", T.DateType())]])


def transform(df):
    """Returns (silver, quarantine). No reading or writing here, so it is easy to test."""
    reason = (F.when(F.col("parcel_id").isNull(), "missing parcel_id")
               .when(F.col("depot_id").isNull() | (F.trim("depot_id") == ""), "missing depot_id")
               .when(F.col("price_gbp").isNull() | (F.col("price_gbp") <= 0), "price not positive"))
    checked = df.withColumn("reason", reason)
    newest = Window.partitionBy("parcel_id").orderBy(F.col("updated_at").desc())
    silver = (checked.where("reason is null").withColumn("rn", F.row_number().over(newest)).where("rn = 1").drop("rn", "reason")
              .withColumn("service_level", F.coalesce("service_level", F.lit("unknown"))))
    return silver, checked.where("reason is not null")


def main():
    p = argparse.ArgumentParser()
    for a in ("--source", "--target", "--quarantine"):
        p.add_argument(a, required=True)
    a, _ = p.parse_known_args()                       # Glue adds its own arguments, so ignore the ones we don't know
    b = SparkSession.builder.appName("silver_parcels").config("spark.sql.sources.partitionOverwriteMode", "dynamic")
    if not a.source.startswith("s3"):
        b = b.master("local[2]").config("spark.sql.shuffle.partitions", "4").config("spark.ui.enabled", "false")
    spark = b.getOrCreate()
    # Files have different columns after 10 December, so match columns by header name, not by position.
    df = None
    for has_service_level in (False, True):
        cols = [f for f in SCHEMA if f.name != "dt" and (has_service_level or f.name != "service_level")]
        day = "dt >= '2026-12-10'" if has_service_level else "dt < '2026-12-10'"
        part = (spark.read.option("header", True).option("enforceSchema", False).schema(T.StructType(cols + [SCHEMA["dt"]])).csv(a.source).where(day))
        df = part if df is None else df.unionByName(part, allowMissingColumns=True)
    silver, bad = transform(df)
    silver.repartition("dt").write.mode("overwrite").partitionBy("dt").parquet(a.target)
    bad.coalesce(1).write.mode("overwrite").partitionBy("dt").parquet(a.quarantine)
    print(f"silver={spark.read.parquet(a.target).count()} quarantine={spark.read.parquet(a.quarantine).count()}")
    spark.stop()


if __name__ == "__main__":
    main()
