"""Silver transform for trips: the code under test."""
from pyspark.sql import DataFrame, Window, functions as F

SILVER_COLUMNS = ["trip_id", "city", "status", "fare_gbp", "updated_at"]

def latest_per_trip(df: DataFrame) -> DataFrame:
    w = Window.partitionBy("trip_id").orderBy(F.col("updated_at").asc())   # BUG: keeps the oldest version
    return df.withColumn("_rn", F.row_number().over(w)).where("_rn = 1").drop("_rn")

def clean_trips(df: DataFrame) -> DataFrame:
    out = (latest_per_trip(df)
           .withColumn("city", F.initcap(F.trim("city")))
           .where(F.col("fare_gbp").isNull() | (F.col("fare_gbp") >= 0)))
    return out.select(*SILVER_COLUMNS)
