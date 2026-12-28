"""ParcelFlow: source data for the course (a fictional UK parcel delivery company). Same data every run.

Sources
  - Orders database (PostgreSQL/RDS in the story): customers, depots, parcels, exported daily as CSV
  - Billing REST API: invoices as paginated JSON, amounts in pence
  - Scanner events: one JSON event each time a parcel is scanned (Kinesis)
Planted problems: 40 exact duplicates, 12 bad rows, a new column from 10 December,
duplicate events, late events and customers who move house.
"""
import csv, io, random
from datetime import date, datetime, timedelta

DEPOTS = [("LDN", "London", "South East"), ("MAN", "Manchester", "North West"), ("BHM", "Birmingham", "Midlands"),
          ("LDS", "Leeds", "Yorkshire"), ("BRS", "Bristol", "South West"), ("GLA", "Glasgow", "Scotland")]
WEIGHTS = [.40, .18, .14, .11, .09, .08]
START, DAYS = date(2026, 12, 1), 14
DUPLICATES, BAD_PRICE, BAD_DEPOT = 40, 6, 6
TS = "%Y-%m-%d %H:%M:%S"


def depots():
    return [{"depot_id": a, "city": b, "region": c} for a, b, c in DEPOTS]


def customers():
    r = random.Random(1)
    return [{"customer_id": f"C{i:05d}", "email": f"customer{i:05d}@example.com",
             "phone": f"+44 7700 900{i % 1000:03d}", "city": r.choices(DEPOTS, WEIGHTS)[0][1]}
            for i in range(1, 1501)]


def clean_parcels():
    r, out = random.Random(2), []
    for d in range(DAYS):
        day = datetime.combine(START + timedelta(days=d), datetime.min.time())
        for _ in range(r.randint(750, 850)):
            booked = day + timedelta(seconds=r.randint(0, 86399))
            kg = round(max(.1, r.gauss(4, 2.5)), 2)
            row = {"parcel_id": f"P{len(out) + 1:07d}", "customer_id": f"C{r.randint(1, 1500):05d}",
                   "depot_id": r.choices(DEPOTS, WEIGHTS)[0][0], "booked_at": booked.strftime(TS),
                   "weight_kg": kg, "price_gbp": round(3.2 + kg * .85, 2),
                   "status": "cancelled" if r.random() < .06 else "delivered",
                   "updated_at": (booked + timedelta(minutes=r.randint(5, 90))).strftime(TS)}
            if d >= 9:                                      # the source team adds a column on 10 December
                row["service_level"] = r.choice(["standard", "standard", "next_day"])
            out.append(row)
    return out


def parcels():
    """What the export really contains: the clean rows plus the planted problems."""
    r, good = random.Random(3), clean_parcels()
    out = list(good)
    out += [dict(x) for x in r.sample(good, DUPLICATES)]
    for i, x in enumerate(r.sample(good, BAD_PRICE + BAD_DEPOT)):
        bad = dict(x, parcel_id=f"X{i:07d}")
        bad.update({"price_gbp": -bad["price_gbp"]} if i < BAD_PRICE else {"depot_id": ""})
        out.append(bad)
    return sorted(out, key=lambda x: (x["booked_at"], x["parcel_id"]))


def by_day(rows, column="booked_at"):
    days = {}
    for x in rows:
        days.setdefault(x[column][:10], []).append(x)
    return dict(sorted(days.items()))


def to_csv(rows):
    cols = list(dict.fromkeys(k for x in rows for k in x))
    buf = io.StringIO()
    w = csv.DictWriter(buf, cols, lineterminator="\n")
    w.writeheader()
    w.writerows(rows)
    return buf.getvalue().encode()


def invoices():
    """One invoice per delivered parcel. 2% are refunded later, as a second row."""
    r, out = random.Random(4), []
    for x in clean_parcels():
        if x["status"] != "delivered":
            continue
        inv = {"invoice_id": "I" + x["parcel_id"][1:], "parcel_id": x["parcel_id"],
               "amount_pence": round(x["price_gbp"] * 100), "type": "charge", "event_time": x["updated_at"]}
        out.append(inv)
        if r.random() < .02:
            later = datetime.strptime(x["updated_at"], TS) + timedelta(hours=r.randint(2, 48))
            out.append(dict(inv, type="refund", event_time=later.strftime(TS)))
    return out


def scans(n=1500):
    """Scanner events for one day, in arrival order. 25 are sent twice and 30 arrive two hours late."""
    r, out = random.Random(5), []
    for i, x in enumerate(clean_parcels()[:n]):
        t = datetime(2026, 12, 14, 8) + timedelta(seconds=i * 7)
        out.append({"event_id": f"E{i:06d}", "parcel_id": x["parcel_id"], "depot_id": x["depot_id"],
                    "event_time": t.strftime(TS), "arrival_time": t.strftime(TS)})
    for e in r.sample(out, 30):
        e["arrival_time"] = (datetime.strptime(e["event_time"], TS) + timedelta(hours=2)).strftime(TS)
    out += [dict(e) for e in r.sample(out, 25)]
    return sorted(out, key=lambda e: (e["arrival_time"], e["event_id"]))


if __name__ == "__main__":
    print(f"depots {len(depots())} | customers {len(customers())} | clean parcels {len(clean_parcels())} | "
          f"exported parcels {len(parcels())} | invoices {len(invoices())} | scans {len(scans())}")
