from datetime import datetime as dt
from transforms import clean_trips, SILVER_COLUMNS

COLS = "trip_id string, city string, status string, fare_gbp double, updated_at timestamp"

def rows(df): return sorted(tuple(r) for r in df.collect())

def test_keeps_latest_version_of_each_trip(spark):
    df = spark.createDataFrame([("T1", "Leeds", "requested", None, dt(2026, 12, 14, 8, 0)),
                                ("T1", "Leeds", "completed", 18.5, dt(2026, 12, 14, 8, 40))], COLS)
    assert rows(clean_trips(df).select("trip_id", "status")) == [("T1", "completed")]

def test_drops_negative_fares_keeps_null_fares(spark):
    df = spark.createDataFrame([("T1", "Leeds", "completed", -4.0, dt(2026, 12, 14)),
                                ("T2", "Leeds", "requested", None, dt(2026, 12, 14))], COLS)
    assert [r.trip_id for r in clean_trips(df).collect()] == ["T2"]

def test_standardises_city(spark):
    df = spark.createDataFrame([("T1", "  lONDON ", "completed", 10.0, dt(2026, 12, 14))], COLS)
    assert clean_trips(df).first().city == "London"

def test_output_schema_is_the_contract(spark):
    df = spark.createDataFrame([("T1", "Leeds", "completed", 10.0, dt(2026, 12, 14))], COLS)
    out = clean_trips(df.withColumn("debug_flag", df.city))
    assert out.columns == SILVER_COLUMNS
    assert dict(out.dtypes)["fare_gbp"] == "double"

def test_empty_input_gives_empty_output(spark):
    assert clean_trips(spark.createDataFrame([], COLS)).count() == 0
