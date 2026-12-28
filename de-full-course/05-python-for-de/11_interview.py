# Python for Data Engineering · Module 10: 6 Python interview questions for data engineers, solved live
# The code from the video, in the order it is shown.

# ---- Q1: keep the latest record per key
events = [{"id": "A", "ts": "2026-12-01T09:00", "status": "placed"},
          {"id": "B", "ts": "2026-12-01T09:05", "status": "placed"},
          {"id": "A", "ts": "2026-12-01T11:30", "status": "shipped"},
          {"id": "A", "ts": "2026-12-01T10:00", "status": "paid"}]     # arrives out of order
latest = {}
for e in events:
    if e["id"] not in latest or e["ts"] > latest[e["id"]]["ts"]:
        latest[e["id"]] = e
[(k, v["status"]) for k, v in latest.items()]

# ---- Q2: a retry decorator
import functools, time
def retry(tries=3, wait=0.1, on=(ConnectionError,)):
    def deco(fn):
        @functools.wraps(fn)
        def wrapper(*a, **kw):
            for i in range(1, tries + 1):
                try: return fn(*a, **kw)
                except on as e:
                    if i == tries: raise
                    print(f"attempt {i} failed: {e}; waiting {wait * 2 ** (i - 1):g}s"); time.sleep(wait * 2 ** (i - 1))
        return wrapper
    return deco

calls = {"n": 0}
@retry(tries=4)
def flaky():
    calls["n"] += 1
    if calls["n"] < 3: raise ConnectionError("network blip")
    return "ok"
flaky()

# ---- Q3: batches of N with a generator
from itertools import islice
def batches(iterable, n):
    it = iter(iterable)
    while batch := list(islice(it, n)):
        yield batch

for b in batches(range(1, 12), 4):
    print(b)

# ---- Q4: the mutable default argument bug
def add_tag(tag, tags=[]):          # bug: the list is created once
    tags.append(tag); return tags
print(add_tag("a"), add_tag("b"))

def add_tag_fixed(tag, tags=None):
    tags = [] if tags is None else tags
    tags.append(tag); return tags
print(add_tag_fixed("a"), add_tag_fixed("b"))

# ---- Q5: count values in a file too big for memory
from collections import Counter
def column(path, name):
    with open(path) as fh:
        idx = fh.readline().strip().split(",").index(name)
        for line in fh:
            yield line.rstrip("\n").split(",")[idx]

Counter(column("landing/orders_2026-12-01.csv", "product_id")).most_common(3)

