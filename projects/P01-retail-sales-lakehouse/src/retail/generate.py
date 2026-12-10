"""Synthetic shop data with the problems real files have.

Writes into <landing>/:
  stores.csv, products.json, sales/sales_YYYYMMDD.csv (one file per day)

Planted problems (so the pipeline has something real to catch):
  * exact duplicate rows (the till system re-sends a batch)
  * quantity 0 or negative (returns keyed in as sales)
  * product ids that are not in the catalogue
  * prices that are not numbers ("N/A")
  * a store id that does not exist
Same seed -> same files, so the numbers in the README and tests never drift.
"""
from __future__ import annotations

import argparse
import csv
import json
import os
import random
from datetime import date, datetime, timedelta

CATEGORIES = {
    "Grocery": ["Rice 5kg", "Olive oil", "Coffee beans", "Pasta", "Tea 100 bags", "Honey"],
    "Electronics": ["Earbuds", "USB-C cable", "Power bank", "Smart bulb", "Keyboard"],
    "Clothing": ["T-shirt", "Jeans", "Hoodie", "Socks 3-pack", "Rain jacket"],
    "Home": ["Mug", "Towel", "Desk lamp", "Pillow", "Frying pan"],
    "Beauty": ["Shampoo", "Sunscreen", "Face wash", "Lip balm"],
}
PRICE = {"Grocery": (2, 15), "Electronics": (8, 80), "Clothing": (6, 60), "Home": (4, 45), "Beauty": (3, 25)}
STORES = [("S01", "London Central", "UK"), ("S02", "Manchester", "UK"), ("S03", "Mumbai Bandra", "India"),
          ("S04", "Bengaluru MG Road", "India"), ("S05", "Toronto Downtown", "Canada"), ("S06", "Dubai Mall", "UAE")]


def generate(landing: str, start: date, days: int, orders_per_day: int = 1500, seed: int = 42) -> dict:
    rng = random.Random(seed)
    os.makedirs(os.path.join(landing, "sales"), exist_ok=True)

    products, pid = [], 100
    for cat, names in CATEGORIES.items():
        lo, hi = PRICE[cat]
        for n in names:
            pid += 1
            products.append({"product_id": f"P{pid}", "name": n, "category": cat,
                             "list_price": round(rng.uniform(lo, hi), 2)})
    with open(os.path.join(landing, "products.json"), "w") as f:
        for p in products:
            f.write(json.dumps(p) + "\n")
    with open(os.path.join(landing, "stores.csv"), "w", newline="") as f:
        w = csv.writer(f); w.writerow(["store_id", "store_name", "country"]); w.writerows(STORES)

    planted = {"duplicates": 0, "bad_qty": 0, "unknown_product": 0, "bad_price": 0, "unknown_store": 0}
    order_no = 0
    for d in range(days):
        day = start + timedelta(days=d)
        rows = []
        for _ in range(orders_per_day):
            order_no += 1
            p = rng.choice(products)
            store = rng.choice(STORES)[0]
            qty = rng.choices([1, 2, 3, 4], [60, 25, 10, 5])[0]
            price = round(p["list_price"] * rng.choice([1, 1, 1, 0.9, 0.8]), 2)
            sold_at = datetime(day.year, day.month, day.day, rng.randint(8, 21), rng.randint(0, 59), rng.randint(0, 59))
            row = [f"O{order_no:07d}", store, p["product_id"], str(qty), f"{price:.2f}", sold_at.isoformat(sep=" ")]
            r = rng.random()
            if r < 0.006:
                row[3] = rng.choice(["0", "-1", "-2"]); planted["bad_qty"] += 1
            elif r < 0.010:
                row[2] = f"P{rng.randint(900, 999)}"; planted["unknown_product"] += 1
            elif r < 0.013:
                row[4] = "N/A"; planted["bad_price"] += 1
            elif r < 0.015:
                row[1] = "S99"; planted["unknown_store"] += 1
            rows.append(row)
        dupes = rng.sample(rows, k=int(len(rows) * 0.01))      # till re-sends a batch
        planted["duplicates"] += len(dupes)
        rows += dupes
        rng.shuffle(rows)
        with open(os.path.join(landing, "sales", f"sales_{day:%Y%m%d}.csv"), "w", newline="") as f:
            w = csv.writer(f); w.writerow(["order_id", "store_id", "product_id", "qty", "price", "sold_at"]); w.writerows(rows)
    return planted


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--landing", default="landing")
    ap.add_argument("--start", default="2026-11-02")
    ap.add_argument("--days", type=int, default=7)
    ap.add_argument("--orders-per-day", type=int, default=1500)
    a = ap.parse_args()
    print(generate(a.landing, date.fromisoformat(a.start), a.days, a.orders_per_day))
