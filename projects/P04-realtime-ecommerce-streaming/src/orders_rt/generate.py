"""Generate a Black Friday order-event stream as small JSON files, one file every 10 minutes.

Each line is one event: created -> paid -> shipped, or created -> (paid) -> cancelled.
What is planted, so the tests can prove the pipeline handles it:
  * duplicates:     ~2% of events are re-sent in the next file (at-least-once delivery)
  * out of order:   some `paid` events arrive one file late, after the `shipped` event of the same order
  * too late:       one `paid` event arrives 95 minutes late, beyond the live stream's 20-minute watermark
  * bad lines:      broken JSON, an unknown event type, an event with no order id

`deliver()` copies files into the landing folder one by one, which is how a test or a demo
simulates files arriving over time.
"""
from __future__ import annotations

import argparse
import json
import os
import random
import shutil
from collections import defaultdict
from datetime import datetime, timedelta

START = datetime(2026, 11, 27, 10, 0, 0)
TICK = timedelta(minutes=10)
TOO_LATE_AMOUNT = "999.00"


def _iso(t: datetime) -> str:
    return t.strftime("%Y-%m-%dT%H:%M:%S")


def generate(outbox: str, ticks: int = 12, orders: int = 180, seed: int = 5) -> dict:
    """Write all files to `outbox` (not yet 'arrived'). Returns the truth the tests check against."""
    rnd = random.Random(seed)
    os.makedirs(outbox, exist_ok=True)
    end = START + ticks * TICK
    events, final_status = [], {}
    seq = 0

    def ev(order, etype, ts, amount, cust, country, channel):
        nonlocal seq
        seq += 1
        e = {"event_id": f"E{seq:06d}", "order_id": order, "event_type": etype, "event_ts": _iso(ts),
             "customer_id": cust, "amount": amount, "country": country, "channel": channel, "_ts": ts}
        events.append(e)
        return e

    for i in range(1, orders + 1):
        oid = f"O{i:05d}"
        cust, country = f"C{rnd.randint(1, 120):04d}", rnd.choice(["AE", "AE", "SA", "GB", "IN", "US"])
        channel = rnd.choice(["web", "app", "app"])
        amount = f"{rnd.randint(1500, 60000) / 100:.2f}"
        t = START + timedelta(seconds=rnd.randint(0, int((end - START).total_seconds()) - 1800))
        ev(oid, "created", t, amount, cust, country, channel)
        status = "created"
        r = rnd.random()
        if r < 0.9:
            t += timedelta(seconds=rnd.randint(20, 240))
            ev(oid, "paid", t, amount, cust, country, channel)
            status = "paid"
            r2 = rnd.random()
            if r2 < 0.7:
                t += timedelta(seconds=rnd.randint(300, 1200))
                ev(oid, "shipped", t, amount, cust, country, channel)
                status = "shipped"
            elif r2 < 0.78:
                t += timedelta(seconds=rnd.randint(60, 900))
                ev(oid, "cancelled", t, amount, cust, country, channel)
                status = "cancelled"
        elif r < 0.95:
            t += timedelta(seconds=rnd.randint(60, 900))
            ev(oid, "cancelled", t, amount, cust, country, channel)
            status = "cancelled"
        final_status[oid] = status

    # the one paid event that arrives far too late for the live stream
    oid = f"O{orders + 1:05d}"
    t = START + timedelta(minutes=5)
    ev(oid, "created", t, TOO_LATE_AMOUNT, "C9999", "AE", "web")
    late = ev(oid, "paid", t + timedelta(seconds=40), TOO_LATE_AMOUNT, "C9999", "AE", "web")
    final_status[oid] = "paid"

    # ---------- deliver into files ----------
    tick_of = lambda ts: min(int((ts - START) / TICK), ticks - 1)  # noqa: E731
    files = defaultdict(list)
    out_of_order = []
    paid_of = {e["order_id"]: e for e in events if e["event_type"] == "paid"}
    shipped_of = {e["order_id"]: e for e in events if e["event_type"] == "shipped"}
    for e in events:
        k = tick_of(e["_ts"])
        if e is late:
            k = ticks - 3                                          # 95 minutes after it happened
        elif (e["event_type"] == "paid" and e["order_id"] in shipped_of and len(out_of_order) < 6
              and tick_of(shipped_of[e["order_id"]]["_ts"]) == k and k < ticks - 1):
            k += 1                                                 # paid lands one file AFTER shipped
            out_of_order.append(e["order_id"])
        files[k].append(e)
    resent = 0
    for k in range(ticks):
        for e in list(files[k]):
            if rnd.random() < 0.02 and e is not late:
                files[min(k + 1, ticks - 1)].append(e)
                resent += 1

    bad_lines = {k: [] for k in range(ticks)}
    bad_lines[2].append('{"event_id": "E900001", "order_id": "O00007", "event_type": "paid", "event_ts": ')   # cut off
    bad_lines[5].append('this is not json')
    bad_lines[8].append('{"event_id": "E900002", "order_id": ')
    bad_lines[4].append(json.dumps({"event_id": "E900003", "order_id": "O00010", "event_type": "teleported",
                                    "event_ts": _iso(START + 4 * TICK), "amount": "1.00"}))
    bad_lines[7].append(json.dumps({"event_id": "E900004", "order_id": "O00011", "event_type": "refund_requested",
                                    "event_ts": _iso(START + 7 * TICK), "amount": "1.00"}))
    bad_lines[6].append(json.dumps({"event_id": "E900005", "order_id": None, "event_type": "paid",
                                    "event_ts": _iso(START + 6 * TICK), "amount": "50.00"}))

    names = []
    for k in range(ticks):
        arrival = START + (k + 1) * TICK
        name = f"events_{arrival:%Y%m%dT%H%M}.json"
        rows = [json.dumps({c: v for c, v in e.items() if not c.startswith("_")}) for e in files[k]] + bad_lines[k]
        rnd.shuffle(rows)
        with open(os.path.join(outbox, name), "w") as f:
            f.write("\n".join(rows) + "\n")
        names.append(name)

    paid_by_window = defaultdict(lambda: [0, 0.0])
    for e in events:
        if e["event_type"] == "paid":
            w = START + int((e["_ts"] - START) / TICK) * TICK
            paid_by_window[w][0] += 1
            paid_by_window[w][1] = round(paid_by_window[w][1] + float(e["amount"]), 2)
    return {"files": names, "events": len(events), "resent": resent, "final_status": final_status,
            "out_of_order": out_of_order, "too_late": {"event_id": late["event_id"], "order_id": oid,
                                                        "window": START, "amount": float(TOO_LATE_AMOUNT)},
            "bad": {"corrupt_json": 3, "unknown_event_type": 2, "missing_order_id": 1},
            "paid_by_window": dict(paid_by_window)}


def deliver(outbox: str, landing: str, names: list[str]) -> None:
    """Simulate arrival: copy files into the landing folder in order, with increasing modification times."""
    os.makedirs(landing, exist_ok=True)
    base = datetime.now().timestamp()
    for i, n in enumerate(names):
        dst = os.path.join(landing, n)
        shutil.copy(os.path.join(outbox, n), dst)
        os.utime(dst, (base + i, base + i))


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description="Generate e-commerce order events")
    ap.add_argument("--outbox", default="outbox")
    ap.add_argument("--landing", default="landing/events")
    ap.add_argument("--deliver", type=int, default=12, help="how many files to deliver now")
    a = ap.parse_args()
    t = generate(a.outbox)
    already = set(os.listdir(a.landing)) if os.path.isdir(a.landing) else set()
    todo = [n for n in t["files"] if n not in already][: a.deliver]
    deliver(a.outbox, a.landing, todo)
    print(f"{t['events']} events in {len(t['files'])} files; delivered {len(todo)} now; resent {t['resent']}; "
          f"out of order {len(t['out_of_order'])}; too late {t['too_late']['event_id']}")
