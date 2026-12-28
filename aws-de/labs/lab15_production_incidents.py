"""Lab 15: six production incidents. Each one shows the wrong number first, then the fix."""
import sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "code"))
import io
from collections import Counter
import duckdb, pyarrow as pa, pyarrow.csv as pc
from awsde import check, step
import parcelflow as pf

rows, days = pf.clean_parcels(), pf.by_day(pf.clean_parcels())
con = duckdb.connect(); one = lambda q: con.execute(q).fetchone()[0]
con.register("parcels", pa.Table.from_pylist([dict(x, service_level=x.get("service_level")) for x in rows]))
con.register("invoices", pa.Table.from_pylist(pf.invoices()))

step("Incident 1: revenue doubled after a retry")
con.execute("create table gold(day varchar, revenue double)")
day_sql = "select substr(booked_at, 1, 10) as day, sum(price_gbp) as revenue from parcels where substr(booked_at, 1, 10) = '2026-12-05' group by 1"
con.execute(f"insert into gold {day_sql}"); once = one("select sum(revenue) from gold")
con.execute(f"insert into gold {day_sql}")
check("append twice", round(one("select sum(revenue) from gold") / once, 2), 2.0)
for _ in range(2):
    con.execute("begin; delete from gold where day = '2026-12-05'"); con.execute(f"insert into gold {day_sql}"); con.execute("commit")
check("replace the day, twice", round(one("select sum(revenue) from gold") / once, 2), 1.0)

step("Incident 2: some parcels never arrive (they were saved late, with an old updated_at)")
seen = {x["parcel_id"] for x in rows[:1000]}; mark = max(x["updated_at"] for x in rows[:1000])
late = [dict(x, updated_at=x["updated_at"]) for x in rows[:1000][-5:] if x["updated_at"] <= mark]
seen -= {x["parcel_id"] for x in late}                       # their transaction committed after our read
check("found by 'updated_at > watermark'", sum(x["updated_at"] > mark for x in late), 0)
from datetime import datetime, timedelta
look_back = (datetime.strptime(mark, pf.TS) - timedelta(days=1)).strftime(pf.TS)
found = {x["parcel_id"] for x in rows[:1000] if x["updated_at"] > look_back} - seen
check("found with a one day overlap and dedupe on parcel_id", len(found), len(late))

step("Incident 3: revenue is too high after joining invoices")
true = round(one("select sum(price_gbp) from parcels where status = 'delivered'"), 2)
fan = round(one("select sum(p.price_gbp) from parcels p join invoices i using (parcel_id)"), 2)
print(f"   true £{true:,.2f} | after the join £{fan:,.2f}")
fixed = round(one("select sum(p.price_gbp) from parcels p join (select parcel_id from invoices group by 1) i using (parcel_id)"), 2)
check("the join multiplied rows with a refund", fan > true, True); check("one invoice row per parcel first", fixed, true)

step("Incident 4: a new column lands in the middle of the file")
old = "parcel_id,status,price_gbp\nP1,delivered,5.00\n"; new = "parcel_id,service_level,status,price_gbp\nP2,next_day,delivered,7.00\n"
by_position = [x.split(",")[1] for x in new.splitlines()[1:]]
check("read by position, status is", by_position, ["next_day"])
tables = [pc.read_csv(io.BytesIO(t.encode())) for t in (old, new)]
check("read by name, status is", pa.concat_tables(tables, promote_options="default")["status"].to_pylist(), ["delivered", "delivered"])

step("Incident 5: one Spark task runs for an hour, the others finish in seconds")
keys = ["LDN"] * 9000 + ["GLA"] * 500 + ["BRS"] * 500
import zlib; part = lambda k: zlib.crc32(k.encode()) % 8
check("rows in the biggest partition", max(Counter(part(k) for k in keys).values()) >= 9000, True)
salted = Counter(part(f"{k}#{i % 32}") for i, k in enumerate(keys))
print("   after adding a salt:", max(salted.values())); check("biggest partition is under 3,000 rows", max(salted.values()) < 3000, True)

step("Incident 6: totals differ from finance by one hour of parcels")
con.execute("set timezone = 'UTC'")
q = "select count(*) from (select timestamptz '2026-07-01 00:30:00+01' t) where {} = date '2026-07-01'"
check("grouped by UTC day", one(q.format("t::date")), 0)
check("grouped by the UK day", one(q.format("(t at time zone 'Europe/London')::date")), 1)
