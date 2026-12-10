"""Generate patient and encounter extracts from two hospitals that disagree on everything.

Site A (patients_site_a.csv, encounters_site_a.csv)
  mrn, first_name, last_name, dob=YYYY-MM-DD, gender=M/F, phone=050 123 4567, national_id=15 digits
Site B (patients_site_b.csv, encounters_site_b.csv)
  patient_no, full_name="LAST, First", birth_date=DD/MM/YYYY, sex=male/female/1/2, mobile=+971-50-123-4567,
  national_id=784-YYYY-NNNNNNN-C (or blank)

All names, numbers and ids are fictional. What is planted:
  * 25 people are patients at both sites; 5 of them have no national id at site B (match by name + date of birth)
  * 2 "look-alikes" at site B: same name as a site A patient, different date of birth (must NOT be merged)
  * encounters: unmapped department code, invalid diagnosis code, discharge before admission,
    unknown patient, duplicate rows, and diagnosis codes written as "i219" instead of "I21.9"
  * 6 readmissions within 30 days, 3 of them at the OTHER hospital (only visible after patient matching)
"""
from __future__ import annotations

import argparse
import csv
import os
import random
from datetime import date, datetime, timedelta

FIRST = ["Aisha", "Omar", "Lina", "Yusuf", "Maya", "Karim", "Sara", "Adam", "Noor", "Rami", "Hana", "Zaid", "Leila", "Samir",
         "Dana", "Tariq", "Mira", "Fadi", "Rana", "Jad", "Salma", "Nabil", "Yara", "Ziad", "Huda"]
LAST = ["Haddad", "Khoury", "Nasser", "Saleh", "Rahman", "Aziz", "Farah", "Mansour", "Qasim", "Darwish", "Hamdan", "Karam",
        "Sabbagh", "Toma", "Issa", "Jaber", "Malik", "Bakr", "Sayegh", "Hariri"]
DEPT_A = {"CARD": "Cardiology", "ORTH": "Orthopaedics", "EMER": "Emergency", "PEDS": "Paediatrics", "ONC": "Oncology"}
DEPT_B = {"101": "Cardiology", "205": "Orthopaedics", "300": "Emergency", "410": "Paediatrics", "520": "Oncology"}
ICD = ["I21.9", "S72.0", "J18.9", "E11.9", "C50.9", "R07.4", "K35.8"]


def _nid(rnd, dob: date) -> str:
    return f"784{dob.year}{rnd.randint(0, 9999999):07d}{rnd.randint(0, 9)}"


def _write(path, rows, cols):
    with open(path, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=cols)
        w.writeheader()
        w.writerows(rows)


def generate(landing: str, people: int = 120, seed: int = 9) -> dict:
    rnd = random.Random(seed)
    os.makedirs(landing, exist_ok=True)
    used_names = set()
    persons = []
    for i in range(people):
        while True:
            fn, ln = rnd.choice(FIRST), rnd.choice(LAST)
            if (fn, ln) not in used_names:      # unique names keep the planted look-alikes the only near-misses
                used_names.add((fn, ln))
                break
        dob = date(1940, 1, 1) + timedelta(days=rnd.randint(0, 80 * 365))
        persons.append({"pid": i, "first": fn, "last": ln, "dob": dob, "gender": rnd.choice("MF"), "nid": _nid(rnd, dob),
                        "phone": f"5{rnd.randint(0, 9)}{rnd.randint(1000000, 9999999)}",
                        "email": f"{fn.lower()}.{ln.lower()}{rnd.randint(1, 99)}@example.com",
                        "postcode": f"{rnd.randint(10000, 99999)}"})
    # site membership: 0..54 only A, 55..79 both (25), 80..119 only B
    for p in persons:
        p["sites"] = ["A"] if p["pid"] < 55 else (["A", "B"] if p["pid"] < 80 else ["B"])
    both = [p for p in persons if p["sites"] == ["A", "B"]]
    no_nid_at_b = {p["pid"] for p in both[:5]}

    pa, pb = [], []
    for p in persons:
        if "A" in p["sites"]:
            p["mrn"] = f"A{100000 + p['pid']}"
            pa.append({"mrn": p["mrn"], "first_name": p["first"], "last_name": p["last"], "dob": str(p["dob"]),
                       "gender": p["gender"], "phone": f"0{p['phone'][:2]} {p['phone'][2:5]} {p['phone'][5:]}",
                       "email": p["email"], "national_id": p["nid"], "postcode": p["postcode"]})
        if "B" in p["sites"]:
            p["pno"] = f"B-{70000 + p['pid']}"
            n = p["nid"]
            pb.append({"patient_no": p["pno"], "full_name": f"{p['last'].upper()}, {p['first']}",
                       "birth_date": p["dob"].strftime("%d/%m/%Y"),
                       "sex": rnd.choice({"M": ["male", "1"], "F": ["female", "2"]}[p["gender"]]),
                       "mobile": f"+971-{p['phone'][:2]}-{p['phone'][2:5]}-{p['phone'][5:]}",
                       "email": p["email"].upper() if rnd.random() < 0.3 else p["email"],
                       "national_id": "" if p["pid"] in no_nid_at_b else f"{n[:3]}-{n[3:7]}-{n[7:14]}-{n[14]}",
                       "postcode": p["postcode"]})
    lookalikes = []
    for k, src in enumerate([persons[3], persons[10]]):             # same name as a site-A-only patient, different person
        dob = src["dob"] + timedelta(days=365 * 7 + 40)
        pno = f"B-{90000 + k}"
        pb.append({"patient_no": pno, "full_name": f"{src['last'].upper()}, {src['first']}", "birth_date": dob.strftime("%d/%m/%Y"),
                   "sex": "female" if src["gender"] == "F" else "male", "mobile": f"+971-55-{rnd.randint(100, 999)}-{rnd.randint(1000, 9999)}",
                   "email": f"{src['first'].lower()}{k}@example.org", "national_id": "", "postcode": str(rnd.randint(10000, 99999))})
        lookalikes.append(pno)
        persons.append({"pid": 1000 + k, "sites": ["B"], "pno": pno, "lookalike": True})

    _write(os.path.join(landing, "patients_site_a.csv"), pa, list(pa[0]))
    _write(os.path.join(landing, "patients_site_b.csv"), pb, list(pb[0]))

    # ---------- encounters: one timeline per person, at least 45 days apart, so no accidental readmissions ----------
    ea, eb = [], []
    seq = {"A": 0, "B": 0}

    def enc(p, site, admit: datetime, los: int, dept_std: str, icd: str, cost: float):
        seq[site] += 1
        disc = admit + timedelta(days=los, hours=rnd.randint(1, 8))
        if site == "A":
            code = [k for k, v in DEPT_A.items() if v == dept_std][0]
            row = {"encounter_id": f"EA{seq['A']:06d}", "mrn": p["mrn"], "admit_ts": admit.strftime("%Y-%m-%d %H:%M"),
                   "discharge_ts": disc.strftime("%Y-%m-%d %H:%M"), "dept_code": code, "diagnosis": icd, "cost": f"{cost:.2f}"}
            ea.append(row)
        else:
            code = [k for k, v in DEPT_B.items() if v == dept_std][0]
            dx = icd.replace(".", "").lower() if rnd.random() < 0.4 else icd
            row = {"encounter_no": f"EB{seq['B']:06d}", "patient_no": p["pno"], "admitted": admit.strftime("%d/%m/%Y %H:%M"),
                   "discharged": disc.strftime("%d/%m/%Y %H:%M"), "ward": code, "dx": dx, "charge": f"{cost:.2f}"}
            eb.append(row)
        return row, disc

    timeline = {}
    for p in persons:
        t = datetime(2026, 1, 1, 8) + timedelta(days=rnd.randint(0, 40), hours=rnd.randint(0, 10))
        rows = []
        for _ in range(rnd.randint(1, 3)):
            site = rnd.choice(p["sites"])
            rows.append(enc(p, site, t, rnd.randint(0, 6), rnd.choice(list(DEPT_A.values())), rnd.choice(ICD),
                            rnd.randint(300, 25000)))
            t += timedelta(days=rnd.randint(45, 60), hours=rnd.randint(0, 5))
        timeline[p["pid"]] = (p, rows)

    readmits = []
    single = {pid for pid, (p, r) in timeline.items() if len(r) == 1 and not p.get("lookalike")}   # no later visit to collide with
    cand_same = sorted(pid for pid in single if len(timeline[pid][0]["sites"]) == 1)[:3]
    cand_cross = sorted(pid for pid in single if len(timeline[pid][0]["sites"]) == 2 and pid not in no_nid_at_b)[:2] + \
        sorted(pid for pid in single if pid in no_nid_at_b)[:1]       # this one needs the name + date-of-birth match
    for pid in cand_same + cand_cross:
        p, rows = timeline[pid]
        first_row, disc = rows[0]
        site_used = "A" if "mrn" in first_row else "B"
        site = site_used if pid in cand_same else ("B" if site_used == "A" else "A")
        admit = disc + timedelta(days=rnd.randint(4, 20))
        r, _ = enc(p, site, admit, rnd.randint(1, 4), "Emergency", "R07.4", rnd.randint(800, 4000))
        readmits.append(r.get("encounter_id") or r.get("encounter_no"))

    # ---------- planted problems ----------
    bad = {"unmapped_department": 0, "invalid_diagnosis": 0, "discharge_before_admit": 0, "unknown_patient": 0}
    some_b = [p for p in persons if "B" in p["sites"] and not p.get("lookalike")]
    some_a = [p for p in persons if "A" in p["sites"]]
    for k in range(4):
        r, _ = enc(some_b[k], "B", datetime(2026, 7, 1 + k, 9), 1, "Cardiology", "I21.9", 1000)
        r["ward"] = "X77"
        bad["unmapped_department"] += 1
    for k in range(3):
        r, _ = enc(some_a[k], "A", datetime(2026, 7, 10 + k, 9), 1, "Oncology", "C50.9", 1000)
        r["diagnosis"] = "ZZZ"
        bad["invalid_diagnosis"] += 1
    for k in range(3):
        r, _ = enc(some_a[k + 5], "A", datetime(2026, 7, 20 + k, 9), 2, "Orthopaedics", "S72.0", 1000)
        r["discharge_ts"], r["admit_ts"] = r["admit_ts"], r["discharge_ts"]
        bad["discharge_before_admit"] += 1
    for k in range(3):
        r, _ = enc(some_b[k + 5], "B", datetime(2026, 7, 25 + k, 9), 1, "Paediatrics", "J18.9", 1000)
        r["patient_no"] = f"B-{99990 + k}"
        bad["unknown_patient"] += 1
    dup = rnd.sample(ea[:100], 2) + rnd.sample(eb[:60], 2)
    for r in dup:
        (ea if "mrn" in r else eb).append(dict(r))

    _write(os.path.join(landing, "encounters_site_a.csv"), ea, list(ea[0]))
    _write(os.path.join(landing, "encounters_site_b.csv"), eb, list(eb[0]))
    _write(os.path.join(landing, "department_mapping.csv"),
           [{"site": "A", "source_code": k, "department": v} for k, v in DEPT_A.items()] +
           [{"site": "B", "source_code": k, "department": v} for k, v in DEPT_B.items()],
           ["site", "source_code", "department"])

    real = [p for p in persons if not p.get("lookalike")]
    return {"people": len(real) + len(lookalikes), "both_sites": len(both), "matched_by_name_dob": len(no_nid_at_b),
            "lookalikes": lookalikes, "bad": bad, "duplicates": len(dup), "readmissions": sorted(readmits),
            "cross_site_readmissions": len(cand_cross), "encounters_total": len(ea) + len(eb),
            "sample_pii": {"national_id": persons[60]["nid"], "email": persons[60]["email"], "mrn": persons[60]["mrn"],
                           "pno": persons[60]["pno"]}}


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description="Generate two hospitals' extracts")
    ap.add_argument("--landing", default="landing")
    ap.add_argument("--seed", type=int, default=9)
    a = ap.parse_args()
    t = generate(a.landing, seed=a.seed)
    print({k: v for k, v in t.items() if k != "sample_pii"})
