# Python for Data (pandas) · Module 10: Python interview questions and classic traps
# The code from the video, in the order it is shown.

# ---- Trap 1: the mutable default argument
def add_tag(tag, tags=[]):          # BUG: one list shared by every call
    tags.append(tag)
    return tags

print(add_tag("promo"))
print(add_tag("email"))             # surprise!

def add_tag_fixed(tag, tags=None):
    tags = [] if tags is None else tags
    tags.append(tag)
    return tags

print(add_tag_fixed("promo"), add_tag_fixed("email"))

# ---- Trap 2: names are references, not copies
a = {"country": "UK", "tags": ["promo"]}
b = a                       # same object
c = dict(a)                 # shallow copy
import copy
d = copy.deepcopy(a)        # full copy

a["country"] = "India"
a["tags"].append("email")
print("b:", b)
print("c:", c)
print("d:", d)

# ---- Trap 3: == vs is, and float maths
x = [1, 2, 3]; y = [1, 2, 3]
print(x == y, x is y)          # equal values, different objects

print(0.1 + 0.2 == 0.3, 0.1 + 0.2)
import math
from decimal import Decimal
print(math.isclose(0.1 + 0.2, 0.3))
print(Decimal("0.10") + Decimal("0.20") == Decimal("0.30"))
print(round(2.5), round(3.5))  # banker's rounding

# ---- Generators: process huge files in constant memory
import sys

def read_events(path):
    with open(path, encoding="utf-8") as f:
        next(f)                                  # skip header
        for line in f:                           # one line at a time
            event_id, customer_id, ts, etype, amount = line.rstrip("\n").split(",")
            yield etype, float(amount)

purchases = sum(amt for etype, amt in read_events("events_big.csv") if etype == "purchase")
print(f"purchase amount: {purchases:,.0f}")

as_list = [n for n in range(1_000_000)]
as_gen = (n for n in range(1_000_000))
print(f"list: {sys.getsizeof(as_list) / 1e6:.1f} MB   generator: {sys.getsizeof(as_gen)} bytes")

# ---- Complexity: list lookups vs set lookups
import time
ids = list(range(200_000))
wanted = list(range(0, 400_000, 200))           # 2,000 lookups

t0 = time.perf_counter(); hits = sum(1 for w in wanted if w in ids)
t_list = time.perf_counter() - t0

id_set = set(ids)
t0 = time.perf_counter(); hits2 = sum(1 for w in wanted if w in id_set)
t_set = time.perf_counter() - t0
print(f"list: {t_list:.3f}s   set: {t_set:.5f}s   same hits: {hits == hits2} ({hits})")

# ---- Coding drill: flatten nested JSON
def flatten(obj, prefix=""):
    out = {}
    for key, value in obj.items():
        name = f"{prefix}{key}"
        if isinstance(value, dict):
            out.update(flatten(value, prefix=f"{name}."))
        else:
            out[name] = value
    return out

event = {"id": 7, "user": {"id": 42, "geo": {"country": "UK", "city": "Leeds"}},
         "device": {"os": "ios"}, "tags": ["promo"]}
flatten(event)

# ---- Coding drill: dedupe, keep latest per key
records = [
    {"customer_id": 1, "email": "a@x.com", "updated": "2025-01-01"},
    {"customer_id": 2, "email": "b@x.com", "updated": "2025-01-03"},
    {"customer_id": 1, "email": "a.new@x.com", "updated": "2025-02-10"},
    {"customer_id": 2, "email": "b@x.com", "updated": "2024-12-30"},
]
latest = {}
for r in records:
    k = r["customer_id"]
    if k not in latest or r["updated"] > latest[k]["updated"]:
        latest[k] = r
for r in latest.values(): print(r)

