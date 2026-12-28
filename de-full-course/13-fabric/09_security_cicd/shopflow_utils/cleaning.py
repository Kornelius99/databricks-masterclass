from pyspark.sql import DataFrame, Window, functions as F

def type_orders(df: DataFrame) -> DataFrame:
    """Bronze strings -> typed columns. Bad quantities become NULL (quarantined later)."""
    return df.select(
        F.trim("order_id").alias("order_id"),
        F.upper(F.trim("customer_id")).alias("customer_id"),
        F.expr("try_cast(quantity AS INT)").alias("quantity"),
        F.to_timestamp("order_ts").alias("order_ts"),
        "_ingested_at")

def latest_per_order(df: DataFrame) -> DataFrame:
    """Keep the most recently ingested version of each order."""
    w = Window.partitionBy("order_id").orderBy(F.col("_ingested_at").desc())
    return df.withColumn("rn", F.row_number().over(w)).where("rn = 1").drop("rn")
