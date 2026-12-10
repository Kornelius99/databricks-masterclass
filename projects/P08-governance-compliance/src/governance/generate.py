"""Insurance claims data (fictional). Some claim notes contain personal data pasted by call-centre staff."""
from __future__ import annotations

import csv
import os
import random
from datetime import date, timedelta

REGIONS = ["north", "south", "east", "west"]
TYPES = ["motor", "home", "travel", "health"]
FIRST = ["Aisha", "Omar", "Lina", "Yusuf", "Maya", "Karim", "Sara", "Adam", "Noor", "Rami"]
LAST = ["Haddad", "Khoury", "Nasser", "Saleh", "Rahman", "Aziz", "Farah", "Mansour"]


def generate(landing: str, customers: int = 400, claims: int = 3000, seed: int = 8) -> dict:
    rnd = random.Random(seed)
    os.makedirs(landing, exist_ok=True)
    cust = []
    for i in range(1, customers + 1):
        fn, ln = rnd.choice(FIRST), rnd.choice(LAST)
        cust.append({"customer_id": f"K{i:05d}", "full_name": f"{fn} {ln}",
                     "national_id": f"{rnd.randint(100, 899)}-{rnd.randint(10, 99)}-{rnd.randint(1000, 9999)}",
                     "email": f"{fn.lower()}.{ln.lower()}{i}@mail.example", "region": rnd.choice(REGIONS)})
    rows, leaks = [], 0
    for j in range(1, claims + 1):
        c = rnd.choice(cust)
        filed = date(2018, 1, 1) + timedelta(days=rnd.randint(0, (date(2026, 11, 30) - date(2018, 1, 1)).days))
        note = rnd.choice(["Photos received", "Waiting for police report", "Garage estimate attached", "Approved by team lead",
                           "Customer called to check status", ""])
        if rnd.random() < 0.03:                    # what really happens in free-text fields
            note = rnd.choice([f"Customer asked to reply to {c['email']}", f"Verified ID {c['national_id']} on the phone"])
            leaks += 1
        rows.append({"claim_id": f"CL{j:06d}", "customer_id": c["customer_id"], "region": c["region"],
                     "claim_type": rnd.choice(TYPES), "amount": f"{rnd.randint(200, 60000)}.00",
                     "status": rnd.choice(["open", "approved", "paid", "rejected"]), "filed_date": str(filed),
                     "adjuster_id": f"ADJ{rnd.randint(1, 25):03d}", "notes": note})
    for name, data in (("customers.csv", cust), ("claims.csv", rows)):
        with open(os.path.join(landing, name), "w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=list(data[0]))
            w.writeheader()
            w.writerows(data)
    return {"customers": customers, "claims": claims, "notes_with_pii": leaks,
            "claims_by_region": {r: sum(1 for x in rows if x["region"] == r) for r in REGIONS},
            "claims_before": lambda d: sum(1 for x in rows if x["filed_date"] < str(d))}
