"""Module 11/12: the RideFlow daily job's tasks (real Spark + Delta work), with optional injected faults."""
import bronze_local as B
FAULTS = {}

def _fault(key):
    f = FAULTS.get(key)
    if f and f["times"] > 0:
        f["times"] -= 1; raise RuntimeError(f["msg"])

def make_tasks(spark):
    def ingest_trips(p):
        _fault("ingest_trips"); B.build_bronze(spark); return f"{spark.table('bronze.trips').count():,} rows"
    def ingest_drivers(p):
        _fault("ingest_drivers"); return f"{spark.table('bronze.drivers').count()} rows"
    def silver_trips(p):
        _fault("silver_trips"); spark.sql(B.SILVER_SQL[0]); spark.sql(B.SILVER_SQL[1]); spark.sql(B.SILVER_SQL[2])
        return f"{spark.table('silver.trips').count():,} rows, {spark.table('silver.trips_quarantine').count()} quarantined"
    def silver_dim_driver(p):
        _fault("silver_dim_driver"); spark.sql(B.SILVER_SQL[3]); return f"{spark.table('silver.dim_driver').count()} rows"
    def gold_fct_trips(p):
        spark.sql("""CREATE OR REPLACE TABLE gold.fct_trips USING DELTA AS SELECT t.*, coalesce(d.driver_key, -1) driver_key
          FROM silver.trips t LEFT JOIN silver.dim_driver d ON t.driver_id = d.driver_id AND t.requested_at >= d.valid_from
          AND t.requested_at < coalesce(d.valid_to, TIMESTAMP'9999-12-31')""")
        return f"{spark.table('gold.fct_trips').count():,} rows"
    def gold_agg_city_day(p):
        spark.sql("""CREATE OR REPLACE TABLE gold.agg_city_day USING DELTA AS SELECT to_date(requested_at) date, city,
          count(*) trips, sum(fare_gbp) revenue_gbp FROM gold.fct_trips GROUP BY 1, 2""")
        return f"{spark.table('gold.agg_city_day').count()} rows"
    def reconcile(p):
        a = spark.sql("SELECT sum(fare_gbp) FROM silver.trips").first()[0]
        b = spark.sql("SELECT sum(revenue_gbp) FROM gold.agg_city_day").first()[0]
        assert a == b, f"silver {a} != gold {b}"; return f"silver £{a:,} = gold £{b:,}"
    return dict(ingest_trips=ingest_trips, ingest_drivers=ingest_drivers, silver_trips=silver_trips,
                silver_dim_driver=silver_dim_driver, gold_fct_trips=gold_fct_trips,
                gold_agg_city_day=gold_agg_city_day, reconcile=reconcile)
