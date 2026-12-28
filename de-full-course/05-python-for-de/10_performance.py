# Python for Data Engineering · Module 9: big files: generators, chunks, vectorised pandas
# The code from the video, in the order it is shown.

# ---- A list loads everything; a generator streams
import csv, os, tracemalloc
def read_rows(path):
    with open(path, newline="") as fh:
        for row in csv.DictReader(fh):
            yield row                        # one row at a time

print(f"file: {os.path.getsize('big_orders.csv') / 1e6:.1f} MB")
tracemalloc.start()
total = sum(int(r["quantity"]) * float(r["unit_price"]) for r in read_rows("big_orders.csv"))
peak = tracemalloc.get_traced_memory()[1]; tracemalloc.stop()
print(f"total {total:,.0f}, peak memory {peak / 1e6:.1f} MB")

# ---- pandas in chunks
import pandas as pd
parts = []
for chunk in pd.read_csv("big_orders.csv", chunksize=250_000):
    chunk["amount"] = chunk["quantity"] * chunk["unit_price"]
    parts.append(chunk.groupby("customer_id")["amount"].sum())
by_cust = pd.concat(parts).groupby(level=0).sum()
print(len(parts), "chunks,", len(by_cust), "customers, total", f"{by_cust.sum():,.0f}")

# ---- Loops vs vectorised
import time
df = pd.read_csv("big_orders.csv")
t = time.perf_counter()
slow = [q * p for q, p in zip(df["quantity"].tolist(), df["unit_price"].tolist())]
loop_s = time.perf_counter() - t
t = time.perf_counter()
fast = df["quantity"] * df["unit_price"]
vec_s = time.perf_counter() - t
print(f"python loop {loop_s:.3f}s   vectorised {vec_s:.4f}s   same total: {round(sum(slow)) == round(fast.sum())}")

