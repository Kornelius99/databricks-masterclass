# Data Engineering System Design · Module 4: Storage design: lakehouse layers, file formats, table formats, partitioning, small files and data modelling
# The code from the video, in the order it is shown.

# ---- Partition by date vs by user
con.execute("COPY events TO 'by_date' (FORMAT parquet, PARTITION_BY (event_date))")
con.execute("COPY events TO 'by_user' (FORMAT parquet, PARTITION_BY (user_id))")
for d in ("by_date", "by_user"):
    n, size = files(d)
    print(f"{d:<8} {n:>5} files, average {size / n / 1024:6.1f} KB per file")

# ---- Pruning: what a query reads
q = "SELECT sum(amount) FROM read_parquet('{}/**/*.parquet', hive_partitioning=true) WHERE event_date = '2026-12-05'"
print(f"revenue on 2026-12-05 : {con.execute(q.format('by_date')).fetchone()[0]:,.2f}")
plan = con.execute("EXPLAIN ANALYZE " + q.format("by_date")).fetchall()[0][1]
line = next(l for l in plan.splitlines() if "Scanning Files" in l)
print("files scanned         :", line.strip("│ ").split(":")[1].strip())

