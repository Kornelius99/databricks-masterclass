# Python for Data Engineering · Module 1: records as dicts, comprehensions, grouping, sorting
# The code from the video, in the order it is shown.

# ---- A row is a dict
import csv
with open("landing/orders_2026-12-01.csv", newline="") as fh:
    rows = list(csv.DictReader(fh))
print(len(rows), "rows")
rows[0]

# ---- Everything from a CSV is text
r = rows[0]
print(type(r["quantity"]), repr(r["quantity"]))
print(r["quantity"] * 2)          # string repetition, not maths!
print(int(r["quantity"]) * 2)

# ---- List comprehensions: filter + transform
def to_num(x):
    try: return float(x)
    except ValueError: return None

amounts = [int(r["quantity"]) * to_num(r["unit_price"])
           for r in rows if to_num(r["unit_price"]) is not None and int(r["quantity"]) > 0]
print(len(amounts), "valid lines, total", round(sum(amounts), 2))

# ---- Grouping: defaultdict and Counter
from collections import defaultdict, Counter
revenue = defaultdict(float)
for r in rows:
    p = to_num(r["unit_price"])
    if p is not None and int(r["quantity"]) > 0:
        revenue[r["product_id"]] += int(r["quantity"]) * p
print(dict(sorted(revenue.items(), key=lambda kv: kv[1], reverse=True)))
print(Counter(r["quantity"] for r in rows).most_common(3))

# ---- Find duplicates with a set
seen, dupes = set(), []
for r in rows:
    key = tuple(r.values())
    if key in seen: dupes.append(r["order_id"])
    seen.add(key)
print("exact duplicates:", dupes)

