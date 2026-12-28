"""Lab 7: Apache Iceberg on S3 and the Glue catalog: upsert, time travel and a new column."""
import sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "code"))
import pyarrow as pa
from pyiceberg.types import StringType
from awsde import *
import parcelflow as pf

COLS = ["parcel_id", "depot_id", "price_gbp", "status", "updated_at"]
to_arrow = lambda rows, cols=COLS: pa.table({c: [x.get(c) for x in rows] for c in cols})

with local_aws():
    make_lake(); cat = iceberg_catalog(); cat.create_namespace("silver")
    day1 = pf.clean_parcels()[:1000]
    step("Create the table and load 1,000 parcels")
    t = cat.create_table("silver.parcels", schema=to_arrow(day1).schema)
    t.append(to_arrow(day1)); first = t.current_snapshot().snapshot_id
    check("rows", t.scan().count(), 1000)
    print("   Glue catalog says:", client("glue").get_table(DatabaseName="silver", Name="parcels")["Table"]["Parameters"]["table_type"])

    step("Next batch: 50 returned parcels and 200 new ones, in one upsert")
    batch = [dict(x, status="returned", updated_at="2026-12-15 09:00:00") for x in day1[:50]] + pf.clean_parcels()[1000:1200]
    r = t.upsert(to_arrow(batch), join_cols=["parcel_id"])
    check("updated, inserted", (r.rows_updated, r.rows_inserted), (50, 200))
    check("rows", t.scan().count(), 1200)
    step("Run the same batch again (a retry)")
    r = t.upsert(to_arrow(batch), join_cols=["parcel_id"])
    check("updated, inserted", (r.rows_updated, r.rows_inserted), (0, 0))

    step("Time travel: how many were returned before the batch?")
    returned = lambda **k: t.scan(row_filter="status == 'returned'", **k).count()
    check("before, now", (returned(snapshot_id=first), returned()), (0, 50))

    step("Add a column without rewriting old files")
    with t.update_schema() as u: u.add_column("service_level", StringType())
    late = [dict(x, updated_at=x["updated_at"]) for x in pf.clean_parcels() if x.get("service_level")][:100]
    t.append(to_arrow(late, COLS + ["service_level"]))
    check("old rows show null, new rows have a value", (t.scan(row_filter="service_level is null").count(), t.scan(row_filter="service_level is not null").count()), (1200, 100))
