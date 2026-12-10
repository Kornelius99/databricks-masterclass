"""Synthetic telecom sales data: weekly order batches, weekly agent snapshots and a commission rules table.

Writes into <landing>/:
  agents/agents_YYYYMMDD.csv        full agent list each week (agents move teams, new agents join)
  orders/orders_YYYYMMDD.csv        each week's new AND updated orders (pending -> completed / cancelled)
  commission_rules.csv              rates and flat amounts by product, team, dates and priority

Planted problems: duplicate rows inside a batch, orders from an agent id that doesn't exist,
orders that change status across batches (including completed -> cancelled clawbacks),
and agents changing team mid-period, so commission must use the team at the time of the sale.
"""
from __future__ import annotations

import argparse
import csv
import os
import random
from datetime import date, datetime, timedelta

PRODUCTS = {"mobile_postpaid": (240, 720), "broadband_100": (300, 480), "broadband_500": (600, 900), "mobile_prepaid": (10, 30)}
TEAMS = ["North", "South", "Enterprise"]
FIRST = ["Aisha", "Ben", "Chloe", "Dev", "Elena", "Farid", "Grace", "Hiro", "Isla", "Jai", "Kofi", "Lena", "Mateo",
         "Nora", "Omar", "Priya", "Quinn", "Ravi", "Sara", "Tom", "Uma", "Vik", "Wen", "Yara", "Zane"]

RULES = [  # rule_id, product, team, valid_from, valid_to, rate_pct, flat_amount, priority, campaign
    ("R01", "mobile_postpaid", "*", "2026-01-01", "9999-12-31", "5.0", "", "0", "standard"),
    ("R02", "mobile_postpaid", "Enterprise", "2026-01-01", "9999-12-31", "7.0", "", "10", "enterprise uplift"),
    ("R03", "broadband_100", "*", "2026-01-01", "9999-12-31", "", "25", "0", "standard"),
    ("R04", "broadband_500", "*", "2026-01-01", "9999-12-31", "", "40", "0", "standard"),
    ("R05", "broadband_500", "*", "2026-11-20", "2026-11-30", "", "60", "20", "black friday"),
    ("R06", "mobile_prepaid", "*", "2026-01-01", "9999-12-31", "0.0", "", "0", "standard"),
]


def generate(landing: str, start: date, weeks: int, new_orders_per_week: int = 700, seed: int = 11) -> dict:
    rng = random.Random(seed)
    for sub in ("agents", "orders"):
        os.makedirs(os.path.join(landing, sub), exist_ok=True)
    with open(os.path.join(landing, "commission_rules.csv"), "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["rule_id", "product", "team", "valid_from", "valid_to", "rate_pct", "flat_amount", "priority", "campaign"])
        w.writerows(RULES)

    agents = {f"A{i:03d}": {"name": FIRST[i - 1], "team": TEAMS[(i - 1) % 3], "region": rng.choice(["UK", "India", "UAE"])}
              for i in range(1, 22)}
    movers = {2: ["A004", "A010"], 4: ["A007"]}          # week -> agents who change team that week
    joiners = {1: ["A022"], 3: ["A023"]}
    planted = {"team_changes": 0, "orphan_orders": 0, "duplicate_rows": 0, "clawbacks": 0}

    open_orders, next_id = [], 1
    for wk in range(weeks):
        snap = start + timedelta(weeks=wk)
        for a in joiners.get(wk, []):
            agents[a] = {"name": FIRST[int(a[1:]) - 1], "team": rng.choice(TEAMS), "region": rng.choice(["UK", "India", "UAE"])}
        for a in movers.get(wk, []):
            agents[a]["team"] = rng.choice([t for t in TEAMS if t != agents[a]["team"]]); planted["team_changes"] += 1
        with open(os.path.join(landing, "agents", f"agents_{snap:%Y%m%d}.csv"), "w", newline="") as f:
            w = csv.writer(f); w.writerow(["agent_id", "agent_name", "team", "region"])
            w.writerows([[k, v["name"], v["team"], v["region"]] for k, v in sorted(agents.items())])

        rows, still_open = [], []
        for o in open_orders:                                   # last week's pending orders move on
            if o["status"] == "pending":
                o["status"] = "completed" if rng.random() < 0.8 else "cancelled"
            elif o["status"] == "completed" and rng.random() < 0.02:
                o["status"] = "cancelled"; planted["clawbacks"] += 1
            else:
                continue
            o["updated_at"] = datetime.combine(snap, datetime.min.time()) + timedelta(hours=rng.randint(1, 150))
            rows.append(dict(o))
            if o["status"] in ("pending", "completed"):
                still_open.append(o)
        for _ in range(new_orders_per_week):
            product = rng.choices(list(PRODUCTS), [40, 25, 15, 20])[0]
            lo, hi = PRODUCTS[product]
            od = snap + timedelta(days=rng.randint(0, 6))
            agent = rng.choice(sorted(agents))
            if rng.random() < 0.01:
                agent = "A999"; planted["orphan_orders"] += 1
            o = {"order_id": f"ORD{next_id:06d}", "agent_id": agent, "product": product,
                 "plan_value": f"{rng.uniform(lo, hi):.2f}", "order_date": od.isoformat(),
                 "status": rng.choices(["pending", "completed", "cancelled"], [40, 55, 5])[0],
                 "updated_at": datetime.combine(od, datetime.min.time()) + timedelta(hours=rng.randint(9, 20))}
            next_id += 1
            rows.append(dict(o))
            if o["status"] != "cancelled":
                still_open.append(o)
        open_orders = still_open
        dupes = rng.sample(rows, k=len(rows) // 100); planted["duplicate_rows"] += len(dupes)
        rows += dupes; rng.shuffle(rows)
        with open(os.path.join(landing, "orders", f"orders_{snap:%Y%m%d}.csv"), "w", newline="") as f:
            w = csv.writer(f); cols = ["order_id", "agent_id", "product", "plan_value", "order_date", "status", "updated_at"]
            w.writerow(cols)
            for r in rows:
                w.writerow([r[c].isoformat(sep=" ") if c == "updated_at" else r[c] for c in cols])
    return planted


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--landing", default="landing")
    ap.add_argument("--start", default="2026-10-05")
    ap.add_argument("--weeks", type=int, default=8)
    a = ap.parse_args()
    print(generate(a.landing, date.fromisoformat(a.start), a.weeks))
