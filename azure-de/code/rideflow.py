"""RideFlow source data for the Azure course (fictional, Uber-style ride platform). Deterministic: seed 42.

Sources (what the real systems would hand us):
  - SQL Server (on-prem): drivers, riders, trips  -> daily CSV exports / ADF copies
  - Payments REST API: payments as paginated JSON
  - Ride events stream: status + GPS events (used in Part 2)
Messy on purpose: duplicates, bad rows, a schema change, late data.
"""
import random, json, csv, os, io
from datetime import datetime, timedelta, timezone

CITIES = ["London", "Manchester", "Birmingham", "Leeds", "Bristol", "Glasgow"]
CITY_W = [0.38, 0.17, 0.14, 0.11, 0.10, 0.10]
START = datetime(2026, 12, 1, tzinfo=timezone.utc)
DAYS = 14

def _rng(): return random.Random(42)

def drivers(r=None):
    r = r or _rng(); out = []
    for i in range(1, 301):
        out.append({"driver_id": f"D{i:04d}", "city": r.choices(CITIES, CITY_W)[0],
                    "joined_date": (datetime(2023, 1, 1) + timedelta(days=r.randint(0, 1400))).date().isoformat(),
                    "vehicle": r.choice(["standard", "standard", "standard", "xl", "electric"]),
                    "rating": round(r.uniform(4.2, 5.0), 2)})
    return out

def riders(r=None):
    r = r or _rng(); out = []
    for i in range(1, 2001):
        out.append({"rider_id": f"U{i:05d}", "email": f"rider{i:05d}@example.com",
                    "phone": f"+44 7700 {r.randint(100000, 999999)}", "home_city": r.choices(CITIES, CITY_W)[0],
                    "signup_date": (datetime(2024, 1, 1) + timedelta(days=r.randint(0, 1000))).date().isoformat()})
    return out

def trips():
    """~1,500 trips a day for 14 days. From 2026-12-10 the source adds a tip_gbp column (schema drift)."""
    r = random.Random(7); drv = drivers(); out = []
    n = 0
    for d in range(DAYS):
        day = START + timedelta(days=d)
        for _ in range(r.randint(1400, 1600)):
            n += 1
            city = r.choices(CITIES, CITY_W)[0]
            ts = day + timedelta(seconds=r.randint(0, 86399))
            km = round(max(0.8, r.gauss(6.5, 3.5)), 1)
            status = "cancelled" if r.random() < 0.12 else "completed"
            fare = round(2.5 + km * 1.45 * (1.3 if city == "London" else 1.0), 2) if status == "completed" else 0.0
            row = {"trip_id": f"T{n:07d}", "rider_id": f"U{r.randint(1, 2000):05d}",
                   "driver_id": r.choice(drv)["driver_id"], "city": city,
                   "requested_at": ts.strftime("%Y-%m-%d %H:%M:%S"), "status": status,
                   "distance_km": km, "fare_gbp": fare,
                   "updated_at": (ts + timedelta(minutes=r.randint(5, 60))).strftime("%Y-%m-%d %H:%M:%S")}
            if day.day >= 10: row["tip_gbp"] = round(r.choice([0, 0, 0, 1, 2, 3]) * 1.0, 2)
            out.append(row)
    # messy rows: 40 exact duplicates (re-sent export), 12 bad rows
    for k in range(40): out.append(dict(out[r.randint(0, len(out) - 1)]))
    for k in range(6):
        b = dict(out[r.randint(0, len(out) - 1)]); b["fare_gbp"] = -abs(b["fare_gbp"]) - 1; out.append(b)
    for k in range(6):
        b = dict(out[r.randint(0, len(out) - 1)]); b["city"] = None; out.append(b)
    return out

def trips_by_day():
    by = {}
    for t in trips(): by.setdefault(t["requested_at"][:10], []).append(t)
    return dict(sorted(by.items()))

def to_csv(rows):
    cols = list(dict.fromkeys(k for row in rows for k in row))
    buf = io.StringIO(); w = csv.DictWriter(buf, cols, extrasaction="ignore"); w.writeheader()
    for row in rows: w.writerow({k: ("" if row.get(k) is None else row.get(k)) for k in cols})
    return buf.getvalue()

def payments():
    """One payment per completed trip; 3% later refunded (a second event). Amounts in pence (integer) like many APIs."""
    r = random.Random(11); out = []; n = 0
    seen = set()
    for t in trips():
        if t["trip_id"] in seen: continue
        seen.add(t["trip_id"])
        if t["status"] != "completed" or t["fare_gbp"] <= 0 or t["city"] is None: continue
        n += 1
        ts = datetime.strptime(t["updated_at"], "%Y-%m-%d %H:%M:%S") + timedelta(seconds=30)
        out.append({"payment_id": f"P{n:07d}", "trip_id": t["trip_id"], "amount_pence": int(round(t["fare_gbp"] * 100)),
                    "currency": "GBP", "status": "captured", "event_time": ts.strftime("%Y-%m-%dT%H:%M:%SZ")})
        if r.random() < 0.03:
            out.append({"payment_id": f"P{n:07d}", "trip_id": t["trip_id"], "amount_pence": int(round(t["fare_gbp"] * 100)),
                        "currency": "GBP", "status": "refunded",
                        "event_time": (ts + timedelta(hours=r.randint(2, 72))).strftime("%Y-%m-%dT%H:%M:%SZ")})
    return out

def api_pages(rows, page_size=500):
    """Simulates GET /payments?page=N: returns pages with a next link, like a real paginated REST API."""
    pages = []
    for i in range(0, len(rows), page_size):
        nxt = i // page_size + 2 if i + page_size < len(rows) else None
        pages.append({"data": rows[i:i + page_size], "page": i // page_size + 1,
                      "next": f"/v1/payments?page={nxt}" if nxt else None})
    return pages

if __name__ == "__main__":
    t = trips(); p = payments()
    print(len(drivers()), len(riders()), len(t), len(p), len(trips_by_day()))
