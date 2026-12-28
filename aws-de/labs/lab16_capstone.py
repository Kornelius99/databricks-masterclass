"""Lab 16, capstone: the whole ParcelFlow pipeline, run twice, reconciled to the penny."""
import sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "code"))
import os, subprocess, tempfile, warnings
from decimal import Decimal
import duckdb, pyarrow as pa, pyarrow.dataset as ds
from awsde import *
import parcelflow as pf

warnings.filterwarnings("ignore", message="Delete operation did not match")   # normal on the first load
ROOT = pathlib.Path(__file__).resolve().parents[1]

def pipeline(tmp):
    s3 = client("s3")
    # 1. Bronze: copy from S3 exactly as it arrived. (On AWS, Spark reads s3:// directly. Locally we copy the files down.)
    for o in s3.list_objects_v2(Bucket=LAKE, Prefix="landing/parcels/")["Contents"]:
        p = pathlib.Path(tmp, o["Key"].replace("landing/parcels", "bronze")); p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(s3.get_object(Bucket=LAKE, Key=o["Key"])["Body"].read())
    # 2. Silver: the same Spark job as lab 6
    r = subprocess.run([sys.executable, str(ROOT / "glue/silver_parcels_job.py"), "--source", f"{tmp}/bronze", "--target", f"{tmp}/silver", "--quarantine", f"{tmp}/quarantine"],
                       capture_output=True, text=True, env=dict(os.environ, PYSPARK_PYTHON=sys.executable))
    if r.returncode: raise SystemExit(r.stderr[-3000:])
    silver = ds.dataset(f"{tmp}/silver", partitioning="hive", exclude_invalid_files=True).to_table()
    bad = ds.dataset(f"{tmp}/quarantine", partitioning="hive", exclude_invalid_files=True).to_table()
    # 3. Gold: one row per day and depot, written to an Iceberg table
    con = duckdb.connect(); con.register("silver", silver)
    con.register("invoices", pa.Table.from_pylist([json.loads(x) for x in s3.get_object(Bucket=LAKE, Key="landing/invoices/all.jsonl")["Body"].read().splitlines()]))
    gold = con.sql("""with net as (select parcel_id, sum(case type when 'refund' then -amount_pence else amount_pence end) pence from invoices group by 1)
        select cast(booked_at::date as varchar) as day, depot_id, count(*)::bigint parcels, sum(price_gbp)::decimal(12,2) booked_gbp, (coalesce(sum(pence), 0) / 100)::decimal(12,2) net_gbp
        from silver left join net using (parcel_id) where status = 'delivered' group by 1, 2 order by 1, 2""").to_arrow_table()
    cat = iceberg_catalog(); cat.create_namespace_if_not_exists("gold")
    t = cat.create_table_if_not_exists("gold.daily_depot", schema=gold.schema)
    t.overwrite(gold)                       # replace, so a re-run gives the same table
    return silver.num_rows, bad.num_rows, t.scan().to_arrow()

with local_aws(), tempfile.TemporaryDirectory() as tmp:
    s3 = make_lake()
    step("Land the raw data in S3")
    for d, rows in pf.by_day(pf.parcels()).items():
        s3.put_object(Bucket=LAKE, Key=f"landing/parcels/dt={d}/parcels.csv", Body=pf.to_csv(rows))
    inv = pf.invoices(); s3.put_object(Bucket=LAKE, Key="landing/invoices/all.jsonl", Body="\n".join(map(json.dumps, inv)).encode())
    step("Run 1"); silver, bad, gold = pipeline(tmp)
    check("source = silver + quarantine + duplicates", len(pf.parcels()), silver + bad + pf.DUPLICATES)
    total = lambda c: sum(gold[c].to_pylist())
    net = Decimal(sum(-i["amount_pence"] if i["type"] == "refund" else i["amount_pence"] for i in inv)) / 100
    check("net revenue in gold = billing system, to the penny", total("net_gbp"), net)
    check("rows: 14 days x 6 depots", gold.num_rows, 84)
    print(f"   parcels {total('parcels'):,} | booked £{total('booked_gbp'):,} | after refunds £{total('net_gbp'):,}")
    step("Run 2: nothing may change"); again = pipeline(tmp)[2]
    key = lambda t: sorted(map(str, t.to_pylist()))
    check("gold is identical", key(again) == key(gold), True)
    print("\nCapstone complete: S3, Spark, Iceberg and the Glue catalog, reconciled.")
