"""Build the two demo files from the ShopFlow dataset.

orders_raw.csv  : 1,000 ShopFlow orders with realistic problems added
orders_day2.csv : the next day's file, with updates to existing orders and new orders
Run: python make_demo_data.py   (writes into ./data)
"""
import csv, random
from pathlib import Path
import pandas as pd

random.seed(42)
SRC = Path(__file__).resolve().parents[1] / "datasets" / "shopflow" / "csv"
OUT = Path(__file__).resolve().parent / "data"
OUT.mkdir(exist_ok=True)

orders = pd.read_csv(SRC / "orders.csv")
items = pd.read_csv(SRC / "order_items.csv")
products = pd.read_csv(SRC / "products.csv")
lines = items.merge(products, on="product_id")
lines["amount"] = lines.quantity * lines.unit_price * (1 - lines.discount_pct / 100)
amount = lines.groupby("order_id").amount.sum().round(2)
orders = orders.merge(amount.rename("amount"), left_on="order_id", right_index=True)
orders["order_ts"] = orders.order_ts.str.slice(0, 19)
orders["channel"] = orders.channel.fillna("")                        # ShopFlow has some orders with no channel
orders = orders.sort_values("order_id")

cols = ["order_id", "customer_id", "order_ts", "status", "channel", "amount"]
day1 = orders.head(1000)[cols].astype(object).to_dict("records")
day2_new = orders.iloc[1000:1060][cols].astype(object).to_dict("records")

rows = [dict(r) for r in day1]
idx = random.sample(range(len(rows)), 80)
for i in idx[:8]:   rows[i]["customer_id"] = ""                         # missing customer
for i in idx[8:14]: rows[i]["amount"] = "N/A"                           # not a number
for i in idx[14:19]: rows[i]["amount"] = -abs(float(rows[i]["amount"]))  # negative amount
for i in idx[19:23]: rows[i]["order_ts"] = "not a date"                 # bad timestamp
for i in idx[23:53]:                                                    # messy status text
    rows[i]["status"] = random.choice([" Completed", "COMPLETED ", "completed ", " Pending"]) \
        if rows[i]["status"] in ("completed", "pending") else rows[i]["status"].upper()
clean = [i for i in range(len(rows)) if i not in set(idx[:23])]
dups = [dict(rows[i]) for i in random.sample(clean, 20)]                # exact duplicates of good rows
rows += dups
random.shuffle(rows)

def write(path, data):
    with open(path, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=cols)
        w.writeheader()
        w.writerows(data)

write(OUT / "orders_raw.csv", rows)

# day 2: 40 existing pending orders now completed (or cancelled), plus 60 new orders
pending = [r for r in day1 if r["status"] == "pending"]
updates = []
for r in pending[:40]:
    u = dict(r)
    u["status"] = random.choice(["completed"] * 4 + ["cancelled"])
    updates.append(u)
write(OUT / "orders_day2.csv", updates + day2_new)
print(len(rows), "rows in orders_raw.csv;", len(updates), "updates +", len(day2_new), "new in orders_day2.csv")
