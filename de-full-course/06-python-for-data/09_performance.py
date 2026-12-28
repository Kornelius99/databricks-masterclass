# Python for Data (pandas) · Module 9: Fast pandas, Parquet, and when to switch tools
# The code from the video, in the order it is shown.

# ---- Load 2 million rows and check memory
t0 = time.perf_counter()
ev = pd.read_csv("events_big.csv", parse_dates=["event_ts"])
print(f"read_csv: {time.perf_counter() - t0:.1f}s, shape {ev.shape}")
print(f"memory:   {ev.memory_usage(deep=True).sum() / 1e6:.0f} MB")
print(ev["event_type"].value_counts())

# ---- Row-by-row apply vs vectorised
s = ev.head(200_000)

t0 = time.perf_counter()
a = s.apply(lambda r: r["amount"] * 1.2 if r["event_type"] == "purchase" else 0.0, axis=1)
t_apply = time.perf_counter() - t0

t0 = time.perf_counter()
v = np.where(s["event_type"] == "purchase", s["amount"] * 1.2, 0.0)
t_vec = time.perf_counter() - t0

print(f"apply(axis=1): {t_apply:.3f}s")
print(f"np.where:      {t_vec:.4f}s   -> {t_apply / t_vec:,.0f}x faster, same result: {np.allclose(a, v)}")

# ---- dtypes: category for repeated text
before = ev["event_type"].memory_usage(deep=True) / 1e6
ev["event_type"] = ev["event_type"].astype("category")
after = ev["event_type"].memory_usage(deep=True) / 1e6

print(f"event_type as string:   {before:6.1f} MB")
print(f"event_type as category: {after:6.1f} MB")
print(ev["event_type"].cat.categories.tolist())

# ---- Parquet vs CSV
ev.to_parquet("out/events_big.parquet", index=False)
csv_mb = os.path.getsize("events_big.csv") / 1e6
pq_mb = os.path.getsize("out/events_big.parquet") / 1e6

t0 = time.perf_counter(); pd.read_parquet("out/events_big.parquet"); t_all = time.perf_counter() - t0
t0 = time.perf_counter(); pd.read_parquet("out/events_big.parquet", columns=["event_type", "amount"]); t_two = time.perf_counter() - t0

print(f"size:  CSV {csv_mb:.0f} MB  vs  Parquet {pq_mb:.0f} MB")
print(f"read all columns: {t_all:.2f}s   read 2 columns: {t_two:.2f}s")
print({k: str(v) for k, v in pd.read_parquet("out/events_big.parquet").dtypes.items()})

# ---- DuckDB on Parquet: SQL speed without a server
import duckdb

t0 = time.perf_counter()
res = duckdb.sql("""
    SELECT event_type, count(*) AS events, round(sum(amount)) AS amount
    FROM 'out/events_big.parquet'
    GROUP BY event_type ORDER BY events DESC
""").df()
print(f"DuckDB: {time.perf_counter() - t0:.3f}s"); res

