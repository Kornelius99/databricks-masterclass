"""Module 8 helpers: land RideFlow trip files day by day, and a bronze stream that behaves like Auto Loader
(Spark file-source stream + checkpoint + availableNow). Auto Loader itself (cloudFiles) is Databricks-only."""
import os, time
import rideflow
DAYS = rideflow.trips_by_day()
BASE_COLS = "trip_id rider_id driver_id city requested_at status distance_km fare_gbp updated_at".split()

def land(day, rows=None, root="landing"):
    p = f"{root}/sqlserver/trips/ingest_date={day}/"; os.makedirs(p, exist_ok=True)
    open(p + "trips.csv", "w").write(rideflow.to_csv(rows if rows is not None else DAYS[day]))
    return p + "trips.csv"

def header(path):
    return open(path).readline().strip().split(",")

def schema_check(path, expected):
    """Compare a landed file's header with the columns bronze expects. Returns (new, missing)."""
    cols = header(path)
    return [c for c in cols if c not in expected], [c for c in expected if c not in cols]

def build_bronze(spark, root="landing"):
    """Land all 14 days and load bronze.trips + bronze.drivers in one batch (start state for modules 9-12)."""
    from pyspark.sql import functions as F, types as T
    for d in DAYS: land(d, root=root)
    cols = BASE_COLS + ["tip_gbp"]
    S = T.StructType([T.StructField(c, T.StringType()) for c in cols])
    spark.sql("CREATE SCHEMA IF NOT EXISTS bronze")
    (spark.read.option("header", True).schema(S).csv(f"{root}/sqlserver/trips/")
       .withColumn("_source_file", F.col("_metadata.file_path")).withColumn("_ingested_at", F.current_timestamp())
       .write.format("delta").mode("overwrite").saveAsTable("bronze.trips"))
    p = f"{root}/sqlserver/drivers/ingest_date=2026-12-14/"; os.makedirs(p, exist_ok=True)
    open(p + "drivers.csv", "w").write(rideflow.to_csv(rideflow.drivers()))
    (spark.read.option("header", True).csv(p).withColumn("_source_file", F.col("_metadata.file_path"))
       .withColumn("_ingested_at", F.current_timestamp()).write.format("delta").mode("overwrite").saveAsTable("bronze.drivers"))
    return spark.table("bronze.trips").count(), spark.table("bronze.drivers").count()

SILVER_SQL = [
 """CREATE OR REPLACE TEMP VIEW _checked AS SELECT *, filter(array(
      CASE WHEN trip_id IS NULL THEN 'trip_id_null' END, CASE WHEN city IS NULL THEN 'city_null' END,
      CASE WHEN fare_gbp < 0 THEN 'fare_negative' END, CASE WHEN requested_at IS NULL THEN 'requested_at_bad' END), x -> x IS NOT NULL) _errors
    FROM (SELECT trip_id, rider_id, driver_id, city, status, try_cast(requested_at AS TIMESTAMP) requested_at,
      try_cast(distance_km AS DOUBLE) distance_km, try_cast(fare_gbp AS DECIMAL(10,2)) fare_gbp, try_cast(tip_gbp AS DECIMAL(10,2)) tip_gbp,
      try_cast(updated_at AS TIMESTAMP) updated_at, _source_file, _ingested_at FROM bronze.trips)""",
 """CREATE OR REPLACE TABLE silver.trips USING DELTA AS SELECT * EXCEPT (_errors, rn) FROM (SELECT *, row_number() OVER
      (PARTITION BY trip_id ORDER BY updated_at DESC, _ingested_at DESC) rn FROM _checked WHERE size(_errors) = 0) WHERE rn = 1""",
 """CREATE OR REPLACE TABLE silver.trips_quarantine USING DELTA AS SELECT * FROM _checked WHERE size(_errors) > 0""",
 """CREATE OR REPLACE TABLE silver.dim_driver USING DELTA AS
    SELECT row_number() OVER (ORDER BY driver_id) driver_key, driver_id, city, vehicle, CAST(rating AS DOUBLE) rating,
      TIMESTAMP'2026-12-01 00:00:00' valid_from,
      CASE WHEN driver_id IN ('D0001','D0002') THEN TIMESTAMP'2026-12-08 00:00:00' END valid_to,
      driver_id NOT IN ('D0001','D0002') is_current FROM bronze.drivers
    UNION ALL SELECT 301, 'D0001', 'Leeds', vehicle, CAST(rating AS DOUBLE), TIMESTAMP'2026-12-08 00:00:00', NULL, true FROM bronze.drivers WHERE driver_id='D0001'
    UNION ALL SELECT 302, 'D0002', city, 'standard', CAST(rating AS DOUBLE), TIMESTAMP'2026-12-08 00:00:00', NULL, true FROM bronze.drivers WHERE driver_id='D0002'""",
]

def build_silver(spark):
    """Bronze + silver as modules 8-9 leave them. D0001 moved to Leeds and D0002 changed car on 2026-12-08 (SCD2)."""
    build_bronze(spark); spark.sql("CREATE SCHEMA IF NOT EXISTS silver")
    for q in SILVER_SQL: spark.sql(q)
    return spark.table("silver.trips").count(), spark.table("silver.dim_driver").count()
