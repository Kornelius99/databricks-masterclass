"""Lab 3: load only what changed from a database, with a watermark in DynamoDB that survives failures."""
import sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "code"))
import sqlite3
from awsde import *
import parcelflow as pf

COLS = ["parcel_id", "customer_id", "depot_id", "booked_at", "weight_kg", "price_gbp", "status", "updated_at"]

with local_aws():
    s3 = make_lake()
    db = sqlite3.connect(":memory:")            # stands in for PostgreSQL on RDS
    db.execute(f"create table parcels ({', '.join(c + (' primary key' if c == 'parcel_id' else '') for c in COLS)})")
    save = lambda rows: db.executemany(f"insert or replace into parcels values ({','.join('?' * len(COLS))})", [[x[c] for c in COLS] for x in rows])
    rows = pf.clean_parcels()
    save([x for x in rows if x["updated_at"] < "2026-12-08"])
    ddb = key_table("etl_control")
    ddb.put_item(TableName="etl_control", Item={"pk": {"S": "parcels"}, "watermark": {"S": "1900-01-01 00:00:00"}})
    get = lambda: ddb.get_item(TableName="etl_control", Key={"pk": {"S": "parcels"}}, ConsistentRead=True)["Item"]["watermark"]["S"]

    def load(crash=False):
        low = get()
        high = db.execute("select max(updated_at) from parcels").fetchone()[0]      # fix the upper limit first
        new = db.execute(f"select {','.join(COLS)} from parcels where updated_at > ? and updated_at <= ?", (low, high)).fetchall()
        if not new:
            return 0
        # The file name comes from the window, so a retry overwrites the same file instead of adding a copy.
        key = f"bronze/parcels/window={low.replace(' ', 'T')}/part.csv"
        s3.put_object(Bucket=LAKE, Key=key, Body=pf.to_csv([dict(zip(COLS, x)) for x in new]))
        if crash:
            raise RuntimeError("network lost after the write")
        ddb.update_item(TableName="etl_control", Key={"pk": {"S": "parcels"}}, UpdateExpression="SET watermark = :h",
                        ConditionExpression="watermark = :l", ExpressionAttributeValues={":h": {"S": high}, ":l": {"S": low}})
        return len(new)

    step("First run takes the full history")
    first = load(); check("rows", first, db.execute("select count(*) from parcels").fetchone()[0])
    step("Second run finds nothing new")
    check("rows", load(), 0)
    step("A week of new parcels plus one changed old parcel")
    save([x for x in rows if x["updated_at"] >= "2026-12-08"])
    save([dict(rows[0], status="returned", updated_at="2026-12-14 12:00:00")])
    before = get()
    try:
        load(crash=True)
    except RuntimeError as e:
        print("   job failed:", e)
    check("watermark did not move after the crash", get(), before)
    second = load()
    check("rows picked up on retry", second, len(rows) - first + 1)
    check("files in bronze (no duplicate from the crash)", s3.list_objects_v2(Bucket=LAKE, Prefix="bronze/")["KeyCount"], 2)
