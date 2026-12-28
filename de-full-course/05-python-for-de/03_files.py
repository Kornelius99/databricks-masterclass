# Python for Data Engineering · Module 2: CSV, JSON lines, nested JSON, Parquet, and reading many files
# The code from the video, in the order it is shown.

# ---- Read every daily file with glob
import csv
from pathlib import Path
all_rows = []
for path in sorted(Path("landing").glob("orders_*.csv")):
    with open(path, newline="") as fh:
        batch = list(csv.DictReader(fh))
    for r in batch: r["_source_file"] = path.name     # lineage: where did this row come from?
    all_rows += batch
    print(path.name, len(batch))
print("total", len(all_rows))

# ---- JSON lines: one record per line
import json
with open("landing/customers.jsonl") as fh:
    customers = [json.loads(line) for line in fh]
print(len(customers), "customers")
customers[0]

# ---- Flatten nested JSON
def flatten(d, prefix=""):
    out = {}
    for k, v in d.items():
        if isinstance(v, dict): out.update(flatten(v, f"{prefix}{k}_"))
        else: out[f"{prefix}{k}"] = v
    return out

flat = [flatten(c) for c in customers]
print(list(flat[0]))
print(sum(1 for c in flat if c["contact_email"] is None), "customers without email")

# ---- Write Parquet, compare sizes
import pandas as pd, os
df = pd.DataFrame(all_rows)
df.to_csv("out_orders.csv", index=False)
df.astype({"order_id": "int64", "quantity": "int64"}).to_parquet("out_orders.parquet", index=False)
for f in ("out_orders.csv", "out_orders.parquet"):
    print(f"{f:<20} {os.path.getsize(f):>7,} bytes")
print(pd.read_parquet("out_orders.parquet").dtypes.astype(str).head(5).to_string())

