"""Lab 5: the Glue Data Catalog: tables, missing partitions and a new source column."""
import sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "code"))
import pyarrow as pa, pyarrow.dataset as ds, pyarrow.parquet as pq
from awsde import *
import parcelflow as pf

BASE = [("parcel_id", "string"), ("depot_id", "string"), ("price_gbp", "double"), ("status", "string")]
serde = {"InputFormat": "org.apache.hadoop.hive.ql.io.parquet.MapredParquetInputFormat",
         "OutputFormat": "org.apache.hadoop.hive.ql.io.parquet.MapredParquetOutputFormat",
         "SerdeInfo": {"SerializationLibrary": "org.apache.hadoop.hive.ql.io.parquet.serde.ParquetHiveSerDe"}}

with local_aws():
    make_lake(); glue, fs = client("glue"), arrow_fs()
    step("Write one Parquet file per day, then describe the data in the catalog")
    days = pf.by_day(pf.parcels())
    for d, rows in days.items():
        names = [c for c, _ in BASE] + (["service_level"] if "service_level" in rows[-1] else [])
        pq.write_table(pa.table({n: [x.get(n) for x in rows] for n in names}), f"{LAKE}/bronze/parcels/dt={d}/part-0.parquet", filesystem=fs)
    glue.create_database(DatabaseInput={"Name": "bronze"})
    def table_input(cols):
        return {"Name": "parcels", "TableType": "EXTERNAL_TABLE", "PartitionKeys": [{"Name": "dt", "Type": "string"}],
                "StorageDescriptor": dict(serde, Location=f"s3://{LAKE}/bronze/parcels/", Columns=[{"Name": n, "Type": t} for n, t in cols])}
    glue.create_table(DatabaseName="bronze", TableInput=table_input(BASE))
    def register(ds_):
        sd = glue.get_table(DatabaseName="bronze", Name="parcels")["Table"]["StorageDescriptor"]
        r = glue.batch_create_partition(DatabaseName="bronze", TableName="parcels", PartitionInputList=[
            {"Values": [d], "StorageDescriptor": dict(sd, Location=f"s3://{LAKE}/bronze/parcels/dt={d}/")} for d in ds_])
        assert not r.get("Errors"), r["Errors"]
    def rows_seen(expression=None):
        """Read like Athena does: ask the catalog for partitions, then open only those folders."""
        kw = {"Expression": expression} if expression else {}
        parts = [p for page in glue.get_paginator("get_partitions").paginate(DatabaseName="bronze", TableName="parcels", **kw) for p in page["Partitions"]]
        return sum(ds.dataset(p["StorageDescriptor"]["Location"][5:], filesystem=fs).count_rows() for p in parts), len(parts)

    all_days = list(days)
    register(all_days[:12])
    step("Report says two days are missing, but the files are in S3")
    check("partitions the catalog knows", rows_seen()[1], 12)
    register(all_days[12:])
    check("rows after adding the two partitions", rows_seen()[0], len(pf.parcels()))
    step("Partition filter: read one day, not fourteen")
    check("rows, partitions", rows_seen("dt = '2026-12-05'"), (len(days["2026-12-05"]), 1))
    step("The source added service_level on 10 December. Compare files with the catalog.")
    known = {c["Name"] for c in glue.get_table(DatabaseName="bronze", Name="parcels")["Table"]["StorageDescriptor"]["Columns"]}
    latest = pq.read_schema(f"{LAKE}/bronze/parcels/dt={all_days[-1]}/part-0.parquet", filesystem=fs)
    new = sorted(set(latest.names) - known)
    check("new columns found", new, ["service_level"])
    glue.update_table(DatabaseName="bronze", TableInput=table_input(BASE + [(n, "string") for n in new]))
    check("columns in the catalog", len(glue.get_table(DatabaseName="bronze", Name="parcels")["Table"]["StorageDescriptor"]["Columns"]), 5)
