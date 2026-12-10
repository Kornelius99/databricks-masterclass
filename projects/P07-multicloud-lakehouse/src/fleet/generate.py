"""Fleet telemetry: 30 trucks report every 5 minutes; one JSON-lines file per hour.

Planted: re-sent readings (duplicates), sensor glitches (engine_temp -999 / 999, fuel above 100),
readings with no device id, and two trucks that overheat (above 110 C for 3+ readings in a row)."""
from __future__ import annotations

import argparse
import json
import os
import random
from datetime import datetime, timedelta

START = datetime(2026, 11, 30, 0, 0)
OVERHEAT = {"TRK007": (START + timedelta(hours=9, minutes=10), 4), "TRK019": (START + timedelta(hours=30, minutes=40), 3)}


def generate(landing: str, hours: int = 48, trucks: int = 30, seed: int = 4) -> dict:
    rnd = random.Random(seed)
    os.makedirs(landing, exist_ok=True)
    readings, glitches, no_device, resent, files = 0, 0, 0, 0, []
    state = {f"TRK{i:03d}": {"fuel": rnd.uniform(40, 100), "lat": 25.2 + rnd.random() / 5, "lon": 55.3 + rnd.random() / 5}
             for i in range(1, trucks + 1)}
    for h in range(hours):
        hour = START + timedelta(hours=h)
        rows = []
        for dev, s in state.items():
            for m in range(0, 60, 5):
                ts = hour + timedelta(minutes=m)
                speed = max(0.0, rnd.gauss(70, 15)) if 5 <= ts.hour <= 22 else 0.0
                s["fuel"] = s["fuel"] - speed / 1500 if s["fuel"] > 12 else 95.0
                temp = round(rnd.uniform(80, 98), 1)
                if dev in OVERHEAT:
                    t0, n = OVERHEAT[dev]
                    if t0 <= ts < t0 + timedelta(minutes=5 * n):
                        temp = round(rnd.uniform(112, 120), 1)
                r = {"device_id": dev, "ts": ts.strftime("%Y-%m-%dT%H:%M:%SZ"), "speed_kmh": round(speed, 1),
                     "engine_temp_c": temp, "fuel_pct": round(s["fuel"], 1), "lat": round(s["lat"], 5), "lon": round(s["lon"], 5)}
                if rnd.random() < 0.002:
                    r["engine_temp_c"] = rnd.choice([-999, 999])
                    glitches += 1
                rows.append(r)
                readings += 1
        for r in rnd.sample(rows, 4):
            rows.append(dict(r))
            resent += 1
        if h % 12 == 5:
            rows.append({"device_id": None, "ts": hour.strftime("%Y-%m-%dT%H:%M:%SZ"), "speed_kmh": 10, "engine_temp_c": 90,
                         "fuel_pct": 50, "lat": 25.2, "lon": 55.3})
            no_device += 1
        rnd.shuffle(rows)
        name = f"telemetry_{hour:%Y%m%d_%H}.json"
        with open(os.path.join(landing, name), "w") as f:
            f.write("\n".join(json.dumps(r) for r in rows) + "\n")
        files.append(name)
    return {"files": files, "readings": readings, "glitches": glitches, "no_device": no_device, "resent": resent,
            "overheat": {d: n for d, (_, n) in OVERHEAT.items()}}


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--landing", default="landing")
    ap.add_argument("--hours", type=int, default=48)
    a = ap.parse_args()
    print({k: v for k, v in generate(a.landing, a.hours).items() if k != "files"})
