from pyspark import pipelines as dp
from pyspark.sql import SparkSession, functions as F
spark = SparkSession.active()
LANDING = "/var/tmp/w13_run/landing/trips"

@dp.table(comment="raw trip events, appended as files land")          # a streaming table
def bronze_trips():
    return (spark.readStream.format("json")
            .schema("trip_id string, city string, status string, fare_gbp double, updated_at timestamp")
            .load(LANDING)
            .withColumn("_source_file", F.col("_metadata.file_name")))
