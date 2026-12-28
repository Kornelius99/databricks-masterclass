"""Lab 8: why the same Athena question can cost 100 times more. Measured on real files."""
import sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "code"))
import csv, io
import duckdb, pyarrow as pa, pyarrow.parquet as pq
from awsde import *
import parcelflow as pf

# Athena SQL charges for data scanned. $5 per TB is the commonly listed rate: check the price page for your Region.
RATE, MINIMUM = 5.0, 10 * 1024**2
SQL = "select depot_id, sum(price_gbp) as revenue from parcels where dt = '2026-12-05' group by 1 order by 1"
NEEDED = {"depot_id", "price_gbp"}

with local_aws():
    s3, fs = make_lake(), arrow_fs()
    days = pf.by_day(pf.clean_parcels())
    names = [n for n in list(days.values())[-1][0]]
    step("Store the same rows twice: CSV and Parquet, one folder per day")
    for d, rows in days.items():
        s3.put_object(Bucket=LAKE, Key=f"csv/dt={d}/p.csv", Body=pf.to_csv([{n: x.get(n, "") for n in names} for x in rows]))
        pq.write_table(pa.table({n: [x.get(n) for x in rows] for n in names}), f"{LAKE}/parquet/dt={d}/p.parquet", filesystem=fs)
    def csv_bytes(prefix): return sum(o["Size"] for o in s3.list_objects_v2(Bucket=LAKE, Prefix=prefix)["Contents"])
    def column_bytes(day):
        """Only the columns the query needs, read from the Parquet footer."""
        m = pq.read_metadata(f"{LAKE}/parquet/dt={day}/p.parquet", filesystem=fs)
        return sum(c.total_compressed_size for g in range(m.num_row_groups) for i in range(m.num_columns)
                   if (c := m.row_group(g).column(i)).path_in_schema in NEEDED)
    scans = {"CSV, no date filter": csv_bytes("csv/"), "CSV, one day": csv_bytes("csv/dt=2026-12-05/"),
             "Parquet, no date filter": sum(column_bytes(d) for d in days), "Parquet, one day": column_bytes("2026-12-05")}
    worst, best = scans["CSV, no date filter"], scans["Parquet, one day"]
    print(f"\n   {'layout':26}{'bytes scanned':>15}{'share':>9}   if the table were 1 TB of CSV")
    for k, v in scans.items():
        print(f"   {k:26}{v:>15,}{v / worst:>9.2%}   ${max(v / worst * 1024**4, MINIMUM) / 1024**4 * RATE:,.4f} per query")
    print("   (the last column is an estimate: it scales our measured share up to 1 TB)")
    check("best layout reads at least 100 times less", worst / best >= 100, True)

    step("Both layouts give the same answer")
    raw = s3.get_object(Bucket=LAKE, Key="csv/dt=2026-12-05/p.csv")["Body"].read().decode()
    con = duckdb.connect()                                    # DuckDB stands in for the Athena engine
    con.register("a", pa.Table.from_pylist([dict(depot_id=x["depot_id"], price_gbp=float(x["price_gbp"]), dt="2026-12-05") for x in csv.DictReader(io.StringIO(raw))]))
    b = pq.ParquetFile(fs.open_input_file(f"{LAKE}/parquet/dt=2026-12-05/p.parquet")).read(columns=sorted(NEEDED))
    con.register("b", b.append_column("dt", pa.array(["2026-12-05"] * b.num_rows)))
    q = lambda t: [(d, round(v, 2)) for d, v in con.execute(SQL.replace("from parcels", f"from {t}")).fetchall()]
    check("same result", q("a") == q("b"), True); print("  ", q("b"))
