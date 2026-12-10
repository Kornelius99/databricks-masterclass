"""Generate a realistic banking feed with known, planted problems.

landing/
  accounts/accounts.csv                       account master + opening balance
  transactions/txn_YYYY-MM-DD.csv             one file per business day from the payments hub
  core/core_balances_YYYY-MM-DD.csv           closing balance per account from the core banking system

What is planted, so the tests can prove the pipeline finds exactly these:
  * bad rows:      amount not numeric, unknown account, bad direction, unsupported currency
  * duplicates:    some transactions are re-sent, in the same file or in the next day's file
  * late arrivals: some transactions land one or two days after the day they happened
  * a lost txn:    one transaction is in the core balance but never reaches the feed (a real break)
  * suspicious:    large cash, structuring (cash deposits just under 10,000), a dormant account
                   waking up, and money passing straight through an account
"""
from __future__ import annotations

import argparse
import csv
import os
import random
from datetime import date, datetime, timedelta
from decimal import Decimal

COLS = ["txn_id", "account_id", "txn_ts", "amount", "direction", "channel", "currency"]
CHANNELS = ["card", "card", "card", "transfer", "online", "atm", "cash"]

# account ids used by the planted cases (kept out of random traffic where it matters)
LARGE_CASH = [("ACC0005", 2, "CR", "12000.00", "11:20"), ("ACC0011", 7, "DR", "15500.00", "15:45")]
STRUCTURING = [("ACC0017", [(3, "09:10", "9400.00"), (3, "12:40", "9850.00"), (3, "16:05", "9200.00"), (3, "20:30", "9990.00")]),
               ("ACC0023", [(8, "22:00", "9500.00"), (9, "02:30", "9700.00"), (9, "07:45", "9300.00")])]
DORMANT = ("ACC0031", 6, "5000.00", "10:15")
PASS_THROUGH = ("ACC0009", 5, ("10:00", "7500.00"), ("10:50", "7200.00"))
LOST = ("ACC0014", 4, "DR", "640.00", "13:00")


def _ts(d: date, hhmm: str, sec: int = 0) -> str:
    h, m = map(int, hhmm.split(":"))
    return datetime(d.year, d.month, d.day, h, m, sec).strftime("%Y-%m-%dT%H:%M:%S")


def generate(landing: str, start: date = date(2026, 11, 2), days: int = 10, accounts: int = 40,
             txns_per_day: int = 200, seed: int = 7) -> dict:
    rnd = random.Random(seed)
    for sub in ("accounts", "transactions", "core"):
        os.makedirs(os.path.join(landing, sub), exist_ok=True)
    as_of = start - timedelta(days=1)
    day = [start + timedelta(days=i) for i in range(days)]

    # ---------- accounts ----------
    accts = []
    for i in range(1, accounts + 1):
        aid = f"ACC{i:04d}"
        last = date(2026, 1, 15) if aid == DORMANT[0] else as_of - timedelta(days=rnd.randint(0, 20))
        accts.append({"account_id": aid, "customer_id": f"C{1000 + i}", "account_type": rnd.choice(["current", "current", "savings"]),
                      "opened_date": str(date(2019, 1, 1) + timedelta(days=rnd.randint(0, 2000))),
                      "opening_balance": f"{rnd.randint(2000, 60000)}.00", "balance_as_of": str(as_of),
                      "last_activity_date": str(last)})
    with open(os.path.join(landing, "accounts", "accounts.csv"), "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(accts[0]))
        w.writeheader()
        w.writerows(accts)
    busy = [a["account_id"] for a in accts if a["account_id"] != DORMANT[0]]

    # ---------- the true transactions (what really happened at the bank) ----------
    true: list[dict] = []
    seq = 0

    def add(d: date, aid: str, ts: str, amount: str, direction: str, channel: str) -> dict:
        nonlocal seq
        seq += 1
        t = {"txn_id": f"T{d:%m%d}{seq:06d}", "account_id": aid, "txn_ts": ts, "amount": amount,
             "direction": direction, "channel": channel, "currency": "USD", "_day": d}
        true.append(t)
        return t

    for d in day:
        for _ in range(txns_per_day):
            add(d, rnd.choice(busy), _ts(d, f"{rnd.randint(0, 23)}:{rnd.randint(0, 59)}", rnd.randint(0, 59)),
                f"{Decimal(rnd.randint(500, 180000)) / 100:.2f}", "CR" if rnd.random() < 0.4 else "DR", rnd.choice(CHANNELS))

    planted_alerts = {"LARGE_CASH": [], "STRUCTURING": [], "DORMANT_REACTIVATION": [], "RAPID_PASS_THROUGH": []}
    for aid, i, dr, amt, hhmm in LARGE_CASH:
        planted_alerts["LARGE_CASH"].append(add(day[i], aid, _ts(day[i], hhmm), amt, dr, "cash")["txn_id"])
    for aid, deposits in STRUCTURING:
        ids = [add(day[i], aid, _ts(day[i], hhmm), amt, "CR", "cash")["txn_id"] for i, hhmm, amt in deposits]
        planted_alerts["STRUCTURING"] += ids[2:]          # the 3rd deposit inside 24h (and every one after) raises it
    aid, i, amt, hhmm = DORMANT
    planted_alerts["DORMANT_REACTIVATION"].append(add(day[i], aid, _ts(day[i], hhmm), amt, "DR", "transfer")["txn_id"])
    aid, i, (t1, a1), (t2, a2) = PASS_THROUGH
    add(day[i], aid, _ts(day[i], t1), a1, "CR", "transfer")
    planted_alerts["RAPID_PASS_THROUGH"].append(add(day[i], aid, _ts(day[i], t2), a2, "DR", "transfer")["txn_id"])
    aid, i, dr, amt, hhmm = LOST
    lost = add(day[i], aid, _ts(day[i], hhmm), amt, dr, "card")

    # ---------- the feed (what the payments hub actually sends us) ----------
    files: dict[date, list[dict]] = {d: [] for d in day}
    late = []
    normal = [t for t in true if t is not lost]
    for t in normal:
        d = t["_day"]
        target = d
        idx = day.index(d)
        if idx < days - 1 and rnd.random() < 0.006:          # arrives one day late
            target = day[idx + 1]
        if idx == 2 and len([x for x in late if x["_lag"] == 2]) == 0 and target == d and t["account_id"] not in ("ACC0017",):
            target = day[idx + 2]                            # one arrives two days late
        if target != d:
            late.append({**t, "_lag": (target - d).days})
        files[target].append(t)
    dupes = 0
    for d in day:
        for t in list(files[d]):
            if rnd.random() < 0.01:
                idx = day.index(d)
                files[day[min(idx + 1, days - 1)] if rnd.random() < 0.5 else d].append(t)   # re-sent
                dupes += 1

    bad = {"amount_not_numeric": 0, "unknown_account": 0, "bad_direction": 0, "unsupported_currency": 0}
    for d in day:
        for k in range(rnd.randint(3, 6)):
            reason = rnd.choice(list(bad))
            bad[reason] += 1
            seq += 1
            row = {"txn_id": f"X{d:%m%d}{seq:06d}", "account_id": rnd.choice(busy), "txn_ts": _ts(d, "12:00"),
                   "amount": "120.00", "direction": "DR", "channel": "card", "currency": "USD"}
            if reason == "amount_not_numeric":
                row["amount"] = rnd.choice(["N/A", "12,50", ""])
            elif reason == "unknown_account":
                row["account_id"] = "ACC9999"
            elif reason == "bad_direction":
                row["direction"] = rnd.choice(["X", "", "CREDIT?"])
            else:
                row["currency"] = rnd.choice(["EUR", "GBP"])
            files[d].append(row)

    for d in day:
        rows = files[d]
        rnd.shuffle(rows)
        with open(os.path.join(landing, "transactions", f"txn_{d}.csv"), "w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=COLS, extrasaction="ignore")
            w.writeheader()
            w.writerows(rows)

    # ---------- core banking closing balances (the source of truth) ----------
    bal = {a["account_id"]: Decimal(a["opening_balance"]) for a in accts}
    for d in day:
        for t in true:
            if t["_day"] == d:
                amt = Decimal(t["amount"])
                bal[t["account_id"]] += amt if t["direction"] == "CR" else -amt
        with open(os.path.join(landing, "core", f"core_balances_{d}.csv"), "w", newline="") as f:
            w = csv.writer(f)
            w.writerow(["account_id", "balance_date", "closing_balance"])
            for aid in sorted(bal):
                w.writerow([aid, str(d), f"{bal[aid]:.2f}"])

    return {"start": start, "days": day, "accounts": len(accts), "true_txns": len(true), "bad": bad,
            "resent": dupes, "late": [(t["txn_id"], t["_day"], t["_lag"]) for t in late],
            "lost": {"txn_id": lost["txn_id"], "account_id": lost["account_id"], "date": lost["_day"],
                     "amount": Decimal(lost["amount"]), "direction": lost["direction"]},
            "alerts": planted_alerts}


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description="Generate banking demo files")
    ap.add_argument("--landing", default="landing")
    ap.add_argument("--days", type=int, default=10)
    ap.add_argument("--seed", type=int, default=7)
    a = ap.parse_args()
    p = generate(a.landing, days=a.days, seed=a.seed)
    print({k: v for k, v in p.items() if k not in ("days", "late")}, "late:", len(p["late"]))
