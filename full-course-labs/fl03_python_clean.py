"""Lakehouse Lab · Data Engineering Full Course · FL03
Python ETL: clean a messy customer import, validate, quarantine

Run from this folder with PySpark 4 + delta-spark (pip install pyspark delta-spark).
Each "# %%" block is one slide of the video; outputs in the video come from running exactly this code.
"""
import os, sys, json, shutil, glob, time
from pyspark.sql import SparkSession, functions as F
from delta import configure_spark_with_delta_pip
from delta.tables import DeltaTable
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
DATA = os.path.join(HERE, "..", "datasets", "shopflow", "csv")
os.makedirs(os.path.join(HERE, "work"), exist_ok=True); os.chdir(os.path.join(HERE, "work"))   # lab outputs go to ./work
spark = configure_spark_with_delta_pip(SparkSession.builder.appName("lakehouse-lab")
        .config("spark.sql.extensions", "io.delta.sql.DeltaSparkSessionExtension")
        .config("spark.sql.catalog.spark_catalog", "org.apache.spark.sql.delta.catalog.DeltaCatalog")).getOrCreate()

# %% Read the raw file and look at it
import csv
with open(f"{DATA}/messy_customers.csv", newline="", encoding="utf-8") as f:
    raw = list(csv.DictReader(f))
print(len(raw), "rows")
for r in raw: print(r)

# %% One small function per rule
import re
from datetime import datetime, date
COUNTRY = {"india": "India", "usa": "USA", "u.s.a": "USA", "us": "USA", "uk": "United Kingdom",
           "united kingdom": "United Kingdom", "uae": "UAE", "china": "China", "germany": "Germany"}
EMAIL = re.compile(r"^[^@\s]+@[^@\s]+\.[a-z]{2,}$")

def clean_name(s):    return " ".join(s.split()).title()          # trims and collapses spaces
def clean_email(s):   return s.strip().lower() or None
def clean_country(s): return COUNTRY.get(s.strip().lower())       # None = unknown country
def parse_date(s):
    s = s.strip()
    for fmt in ("%Y-%m-%d", "%d/%m/%Y", "%Y/%m/%d"):
        try: return datetime.strptime(s, fmt).date()
        except ValueError: pass
    return None                                                    # '', 'N/A', 2024-13-01

print(clean_name("  ava patel "), "|", clean_email("AVA.PATEL@Example.com "), "|", clean_country(" UK"), "|",
      parse_date("05/03/2024"), parse_date("2024-13-01"))

# %% Clean, validate, deduplicate, quarantine
good, quarantine, seen = [], [], set()
for i, r in enumerate(raw, start=2):                 # start=2: line numbers in the file (line 1 is the header)
    row = {"full_name": clean_name(r["full_name"]), "email": clean_email(r["email"]),
           "country": clean_country(r["country"]), "signup_date": parse_date(r["signup_date"])}
    problems = []
    if not row["email"]:                        problems.append("missing email")
    elif not EMAIL.match(row["email"]):         problems.append("invalid email")
    if row["country"] is None:                  problems.append(f"unknown country {r['country']!r}")
    if row["signup_date"] is None:              problems.append(f"bad date {r['signup_date']!r}")
    if problems:
        quarantine.append({"line": i, **r, "reason": "; ".join(problems)}); continue
    if row["email"] in seen:
        quarantine.append({"line": i, **r, "reason": "duplicate email"}); continue
    seen.add(row["email"]); good.append(row)

for g in good: print("OK ", g["full_name"], g["email"], g["country"], g["signup_date"])
for q in quarantine: print("BAD", q["line"], q["full_name"].strip(), "->", q["reason"])

# %% Write the outputs and reconcile
import json
with open("customers_clean.csv", "w", newline="") as f:
    w = csv.DictWriter(f, fieldnames=["full_name", "email", "country", "signup_date"]); w.writeheader(); w.writerows(good)
with open("customers_quarantine.jsonl", "w") as f:
    for q in quarantine: f.write(json.dumps(q) + "\n")
print(f"in {len(raw)} = clean {len(good)} + quarantine {len(quarantine)} -> {'OK' if len(raw) == len(good) + len(quarantine) else 'MISMATCH'}")
print(open("customers_clean.csv").read().splitlines()[:3])
