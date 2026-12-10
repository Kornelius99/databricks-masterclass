"""A mobile operator's raw data, Jan-Nov 2026, with the problems a real churn project meets.

Planted:
  * customers.csv is TODAY's export: `status`, `cancel_date` and the *current* plan. Using them for a past snapshot leaks the future.
  * Behaviour before churn: usage fades, tickets and failed payments rise in the last 30-45 days (the real signal).
  * Noise: some loyal customers also go quiet for a while; some churners give no warning.
  * An outage in the east region (Jun-Jul) raises tickets and churn.
  * 2026-11-01: a new plan `unlimited_5g` launches; a quarter of customers move and their data use triples (drift).
  * Raw usage has duplicate rows and negative readings.
"""
from __future__ import annotations

import os
from datetime import date, timedelta

import numpy as np
import pandas as pd

START, END = date(2026, 1, 1), date(2026, 11, 30)
PLANS = {"basic": 15.0, "standard": 30.0, "premium": 55.0, "unlimited_5g": 45.0}
LAUNCH_5G = date(2026, 11, 1)


def generate(out: str, n: int = 2000, seed: int = 9) -> dict:
    rng = np.random.default_rng(seed)
    os.makedirs(out, exist_ok=True)
    days = pd.date_range(START, END, freq="D")
    ids = [f"C{i:05d}" for i in range(1, n + 1)]
    signup = [date(2023, 1, 1) + timedelta(days=int(d)) for d in rng.integers(0, (date(2026, 9, 30) - date(2023, 1, 1)).days, n)]
    plan = rng.choice(["basic", "standard", "premium"], n, p=[0.35, 0.45, 0.20])
    contract = rng.choice(["monthly", "annual", "two_year"], n, p=[0.55, 0.35, 0.10])
    autopay = rng.random(n) < 0.6
    region = rng.choice(["north", "south", "east", "west"], n)
    frailty = rng.lognormal(0, 0.5, n)

    # monthly hazard -> cancel date
    base = np.select([contract == "monthly", contract == "annual"], [0.035, 0.012], 0.004)
    base = base * np.where(autopay, 1.0, 1.7) * np.where(plan == "basic", 1.4, 1.0) * frailty
    cancel = [None] * n
    for i in range(n):
        m = date(2026, 1, 1)
        while m <= END:
            nxt = (m.replace(day=28) + timedelta(days=4)).replace(day=1)
            h = base[i] * (2.5 if region[i] == "east" and m.month in (6, 7) else 1.0)
            if signup[i] < m and rng.random() < h:
                cancel[i] = m + timedelta(days=int(rng.integers(0, (nxt - m).days)))
                break
            m = nxt
    warns = rng.random(n) < 0.8                       # 20% of churners give no warning at all
    quiet = rng.random(n) < 0.12                      # loyal customers who go quiet for a while
    quiet_start = [START + timedelta(days=int(d)) for d in rng.integers(30, 300, n)]

    # plan changes: some upgrades during the year, then the 5G launch
    changes = []
    for i in range(n):
        if rng.random() < 0.08:
            d = START + timedelta(days=int(rng.integers(20, 290)))
            changes.append((ids[i], d, rng.choice([p for p in ("basic", "standard", "premium") if p != plan[i]])))
        if (cancel[i] is None or cancel[i] > LAUNCH_5G) and rng.random() < 0.25:
            changes.append((ids[i], LAUNCH_5G + timedelta(days=int(rng.integers(0, 20))), "unlimited_5g"))
    ch = pd.DataFrame(changes, columns=["customer_id", "change_date", "new_plan"]).sort_values(["customer_id", "change_date"])

    # daily usage
    rows = []
    mins = rng.lognormal(3.0, 0.5, n)
    gb = rng.lognormal(0.0, 0.6, n)
    ch_by = {c: g for c, g in ch.groupby("customer_id")}
    for i in range(n):
        first = max(pd.Timestamp(signup[i]), days[0])
        last = pd.Timestamp(cancel[i]) - pd.Timedelta(days=1) if cancel[i] else days[-1]
        d = days[(days >= first) & (days <= last)]
        if not len(d):
            continue
        mult = np.ones(len(d))
        if cancel[i] and warns[i]:
            left = (pd.Timestamp(cancel[i]) - d).days.values
            mult = np.where(left < 45, 0.25 + 0.75 * left / 45, 1.0)
        if quiet[i]:
            off = (d - pd.Timestamp(quiet_start[i])).days.values
            mult = np.where((off >= 0) & (off < 40), mult * 0.35, mult)
        five_g = np.zeros(len(d), bool)
        if ids[i] in ch_by:
            g = ch_by[ids[i]]
            fg = g.loc[g.new_plan == "unlimited_5g", "change_date"]
            if len(fg):
                five_g = d >= pd.Timestamp(fg.iloc[0])
        active = rng.random(len(d)) < 0.9 * np.clip(mult, 0.2, 1)
        m = np.round(rng.poisson(mins[i] * mult) * active, 0)
        g = np.round(rng.gamma(2.0, gb[i] / 2 * mult) * np.where(five_g, 3.0, 1.0) * active, 3)
        rows.append(pd.DataFrame({"customer_id": ids[i], "usage_date": d.date, "minutes": m, "data_gb": g}))
    usage = pd.concat(rows, ignore_index=True)
    usage = usage[(usage.minutes > 0) | (usage.data_gb > 0)]
    dup = usage.sample(400, random_state=1)
    bad = usage.sample(25, random_state=2).assign(minutes=-1.0)
    usage = pd.concat([usage, dup, bad]).sample(frac=1, random_state=3)

    # support tickets and payments
    tickets, payments = [], []
    for i in range(n):
        lo = max(signup[i], START)
        hi = (cancel[i] - timedelta(days=1)) if cancel[i] else END
        span = (hi - lo).days + 1
        if span <= 0:
            continue
        rate = np.full(span, 0.006)
        if region[i] == "east":
            o0, o1 = (date(2026, 6, 5) - lo).days, (date(2026, 7, 20) - lo).days
            rate[max(o0, 0):max(o1, 0)] *= 6
        if cancel[i] and warns[i]:
            rate[-30:] *= 8
        for k in np.nonzero(rng.random(span) < rate)[0]:
            tickets.append((f"T{len(tickets) + 1:06d}", ids[i], lo + timedelta(days=int(k)),
                            rng.choice(["billing", "network", "device", "plan_change"])))
        m = date(lo.year, lo.month, 1)
        while m <= hi:
            due = m.replace(day=5)
            if lo <= due <= hi:
                p_fail = 0.03 * (1.0 if autopay[i] else 2.5) * (6 if cancel[i] and warns[i] and (cancel[i] - due).days < 45 else 1)
                payments.append((ids[i], due, PLANS[plan[i]], "failed" if rng.random() < p_fail else "paid"))
            m = (m.replace(day=28) + timedelta(days=4)).replace(day=1)

    today_plan = plan.copy().astype(object)
    for c, g in ch_by.items():
        today_plan[int(c[1:]) - 1] = g.new_plan.iloc[-1]
    cust = pd.DataFrame({"customer_id": ids, "signup_date": signup, "plan": today_plan, "contract": contract,
                         "autopay": autopay, "region": region,
                         "status": ["cancelled" if c else "active" for c in cancel], "cancel_date": cancel})
    canc = cust.loc[cust.cancel_date.notna(), ["customer_id", "cancel_date"]].assign(
        reason=lambda x: rng.choice(["price", "network", "competitor", "moving", "other"], len(x)))
    initial = pd.DataFrame({"customer_id": ids, "plan": plan})

    cust.to_csv(f"{out}/customers.csv", index=False)
    initial.to_csv(f"{out}/plans_at_signup.csv", index=False)
    ch.to_csv(f"{out}/plan_changes.csv", index=False)
    canc.to_csv(f"{out}/cancellations.csv", index=False)
    usage.to_csv(f"{out}/usage_daily.csv", index=False)
    pd.DataFrame(tickets, columns=["ticket_id", "customer_id", "opened_date", "category"]).to_csv(f"{out}/tickets.csv", index=False)
    pd.DataFrame(payments, columns=["customer_id", "due_date", "amount", "result"]).to_csv(f"{out}/payments.csv", index=False)
    return {"customers": n, "churned": int(sum(c is not None for c in cancel)), "usage_rows": len(usage),
            "duplicate_usage": len(dup), "bad_usage": len(bad), "tickets": len(tickets), "plan_changes": len(ch),
            "moved_to_5g": int((ch.new_plan == "unlimited_5g").sum()),
            "churn_by_month": pd.Series([c.month for c in cancel if c]).value_counts().sort_index().to_dict()}


if __name__ == "__main__":
    import sys
    print(generate(sys.argv[1] if len(sys.argv) > 1 else "landing"))
