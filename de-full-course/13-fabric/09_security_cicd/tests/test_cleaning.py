import pytest
from pyspark.sql import SparkSession
from shopflow_utils.cleaning import type_orders, latest_per_order

@pytest.fixture(scope="session")
def spark():
    return (SparkSession.builder.master("local[1]")
            .config("spark.ui.enabled", "false").getOrCreate())

def test_bad_quantity_becomes_null(spark):
    df = spark.createDataFrame([(" O1 ", "c1", "abc", "2026-12-01 09:00:00", "2026-12-01 10:00:00")],
        "order_id string, customer_id string, quantity string, order_ts string, _ingested_at string")
    row = type_orders(df).first()
    assert (row.order_id, row.customer_id, row.quantity) == ("O1", "C1", None)

def test_latest_version_wins(spark):
    df = spark.createDataFrame([("O1", 1, "2026-12-01 10:00"), ("O1", 2, "2026-12-02 10:00")],
                               "order_id string, quantity int, _ingested_at string")
    rows = latest_per_order(df).collect()
    assert len(rows) == 1 and rows[0].quantity == 2
