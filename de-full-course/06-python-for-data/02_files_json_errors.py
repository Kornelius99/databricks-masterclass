# Python for Data (pandas) · Module 2: Files, JSON, APIs and error handling
# The code from the video, in the order it is shown.

# ---- Reading a CSV with the standard library
import csv

with open("customers.csv", newline="", encoding="utf-8") as f:
    rows = list(csv.DictReader(f))

print(len(rows))
print(rows[0])
print(type(rows[0]["customer_id"]))

# ---- Counting and grouping with plain Python
from collections import Counter, defaultdict

by_segment = Counter(r["segment"] for r in rows)
print(by_segment)

signups = defaultdict(int)
for r in rows:
    signups[r["signup_date"][:4]] += 1     # year
print(dict(signups))

# ---- JSON: nested data from APIs
import json

with open("api_orders_page1.json") as f:
    page = json.load(f)

print(page.keys(), "has_more =", page["has_more"])
for o in page["results"]:
    items = [(i["product_id"], i["qty"]) for i in o["items"]]
    print(o["order_id"], o["customer"]["id"], o["status"], items)

# ---- Calling a real API (the pattern)
# (shown, not run) Shown in the video, not run.
# import requests
# 
# def fetch_all_orders(base_url, token):
#     results, page = [], 1
#     while True:
#         resp = requests.get(f"{base_url}/orders",
#                             params={"page": page},
#                             headers={"Authorization": f"Bearer {token}"},
#                             timeout=30)
#         resp.raise_for_status()           # HTTP 4xx/5xx -> exception
#         body = resp.json()
#         results.extend(body["results"])
#         if not body["has_more"]:
#             return results
#         page += 1

# ---- Writing files: CSV and JSON
flat = [{"order_id": o["order_id"], "customer_id": o["customer"]["id"],
         "n_items": len(o["items"])} for o in page["results"]]

with open("out/orders_flat.csv", "w", newline="") as f:
    w = csv.DictWriter(f, fieldnames=["order_id", "customer_id", "n_items"])
    w.writeheader(); w.writerows(flat)

with open("out/orders_flat.json", "w") as f:
    json.dump(flat, f, indent=2)

print(open("out/orders_flat.csv").read())

# ---- pathlib: work with paths, not strings
from pathlib import Path

data = Path(".")
for p in sorted(data.glob("*.csv")):
    print(f"{p.name:22} {p.stat().st_size / 1024:>10,.1f} KB")

out = data / "out" / "2024-06-01"      # joins paths safely
out.mkdir(parents=True, exist_ok=True)
print(out, out.exists())

# ---- Errors: catch what you expect, nothing more
def to_int(value):
    try:
        return int(value)
    except (TypeError, ValueError):
        return None

print([to_int(v) for v in ["42", " 7 ", "N/A", None, "3.5"]])

try:
    open("missing_file.csv")
except FileNotFoundError as e:
    print("Skipping:", e)

# ---- Retries with backoff for flaky systems
import time, random

def with_retries(fn, attempts=4, base_delay=0.01):
    for i in range(1, attempts + 1):
        try:
            return fn()
        except ConnectionError as e:
            if i == attempts:
                raise                         # give up, loudly
            wait = base_delay * 2 ** (i - 1)
            print(f"attempt {i} failed ({e}); retrying in {wait:.2f}s")
            time.sleep(wait)

calls = iter([ConnectionError("timeout"), ConnectionError("503"), "OK: 200 rows"])
def flaky():
    r = next(calls)
    if isinstance(r, Exception): raise r
    return r

print(with_retries(flaky))

