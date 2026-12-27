"""RideFlow (fictional, Uber-style) synthetic data for the Databricks course. Deterministic (seeded)."""
import random, datetime as dt, json, os, csv
CITIES = ["London", "Manchester", "Leeds", "Bristol", "Glasgow"]
def drivers(n=40, seed=7):
    r = random.Random(seed)
    return [dict(driver_id=f"D{i:03d}", name=f"Driver {i:03d}", city=r.choice(CITIES), rating=round(r.uniform(3.9, 5.0), 2),
                 joined=str(dt.date(2024, 1, 1) + dt.timedelta(days=r.randint(0, 700)))) for i in range(1, n + 1)]
def trips(day="2026-12-01", n=500, seed=None, dupes=0, null_fares=0, drift=False):
    d0 = dt.datetime.fromisoformat(day); r = random.Random(seed if seed is not None else int(d0.strftime("%Y%m%d")))
    out = []
    for i in range(n):
        start = d0 + dt.timedelta(seconds=r.randint(0, 86399)); mins = r.randint(4, 55)
        row = dict(trip_id=f"T{d0:%m%d}{i:05d}", driver_id=f"D{r.randint(1, 40):03d}", rider_id=f"R{r.randint(1, 3000):05d}",
                   city=r.choice(CITIES), start_ts=start.isoformat(sep=" "), end_ts=(start + dt.timedelta(minutes=mins)).isoformat(sep=" "),
                   distance_km=round(mins * r.uniform(0.25, 0.6), 2), fare_gbp=round(2.5 + mins * r.uniform(0.6, 1.1), 2),
                   status=r.choices(["completed", "cancelled"], [93, 7])[0])
        if drift: row["tip_gbp"] = round(r.choice([0, 0, 1, 2, 3.5]), 2)
        out.append(row)
    for j in range(null_fares): out[j * 7 % n]["fare_gbp"] = None
    out += [dict(out[k * 11 % n]) for k in range(dupes)]
    return out
def payments(trip_rows, seed=3):
    r = random.Random(seed)
    return [dict(payment_id=f"P{t['trip_id'][1:]}", trip_id=t["trip_id"], method=r.choice(["card", "card", "wallet", "cash"]),
                 amount_gbp=t["fare_gbp"], paid_ts=t["end_ts"]) for t in trip_rows if t["status"] == "completed"]
def gps_events(n=200, day="2026-12-01", seed=11, late=0):
    r = random.Random(seed); d0 = dt.datetime.fromisoformat(day) + dt.timedelta(hours=8); ev = []
    for i in range(n):
        ts = d0 + dt.timedelta(seconds=i * 3)
        ev.append(dict(event_id=f"E{i:06d}", driver_id=f"D{r.randint(1, 40):03d}", lat=round(51.5 + r.uniform(-.1, .1), 5),
                       lon=round(-0.12 + r.uniform(-.15, .15), 5), speed_kmh=round(r.uniform(0, 70), 1), event_ts=ts.isoformat(sep=" ")))
    for k in range(late): ev[-1 - k]["event_ts"] = (d0 - dt.timedelta(minutes=30 + k)).isoformat(sep=" ")
    return ev
def write_csv(rows, path):
    os.makedirs(os.path.dirname(path), exist_ok=True); cols = list(dict.fromkeys(k for r in rows for k in r))
    with open(path, "w", newline="") as f:
        w = csv.DictWriter(f, cols); w.writeheader(); [w.writerow({k: ("" if r.get(k) is None else r.get(k)) for k in cols}) for r in rows]
    return path
def write_json(rows, path):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w") as f: [f.write(json.dumps(r) + "\n") for r in rows]
    return path
