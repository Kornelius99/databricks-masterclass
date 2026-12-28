# DevOps for Data Engineering · Module 8: Deploying and operating pipelines: environments, write-audit-publish, rollback, monitoring
# The code from the video, in the order it is shown.

# ---- Config per environment
def load_config(env: str) -> dict:
    cfg = json.load(open(f"config/{env}.json"))
    cfg["env"] = env
    return cfg

for env in ["dev", "prod"]:
    c = load_config(env)
    print(f"{env:<5} catalog={c['catalog']:<14} alerts={c['alert_channel']:<17} sample={c['sample_pct']}%")

# ---- Write and audit today's revenue
def audit(table: str) -> list[str]:
    problems = []
    n, nulls, neg, dupes = q(f"""SELECT count(*), count(*) - count(revenue), count_if(revenue < 0),
                                 count(*) - count(DISTINCT (day, city)) FROM {table}""")[0]
    if n == 0:     problems.append("table is empty")
    if nulls:      problems.append(f"{nulls} NULL revenue rows")
    if neg:        problems.append(f"{neg} negative revenue rows")
    if dupes:      problems.append(f"{dupes} duplicate day/city rows")
    return problems

def publish(version: str, rows: list[tuple]):
    con.execute(f"CREATE OR REPLACE TABLE staging.daily_revenue_{version} (day DATE, city VARCHAR, revenue DOUBLE)")
    con.executemany(f"INSERT INTO staging.daily_revenue_{version} VALUES (?, ?, ?)", rows)
    problems = audit(f"staging.daily_revenue_{version}")
    if problems:
        print(f"{version}: AUDIT FAILED -> not published:", "; ".join(problems))
        return
    con.execute(f"CREATE OR REPLACE VIEW gold.daily_revenue AS SELECT * FROM staging.daily_revenue_{version}")
    print(f"{version}: audit passed -> published")

# ---- Day 1: a good load is published
publish("v2", [("2026-12-15", "Leeds", 1910.0), ("2026-12-15", "London", 2240.0)])
print(q("SELECT day, city, revenue FROM gold.daily_revenue ORDER BY day, city"))

# ---- Day 2: a broken load is stopped
publish("v3", [("2026-12-16", "Leeds", 1880.0), ("2026-12-16", "Leeds", 1880.0),
               ("2026-12-16", "London", None)])
print(q("SELECT max(day) FROM gold.daily_revenue"))

# ---- Freshness and volume checks
now = dt.datetime(2026, 12, 16, 9, 0)
sla_hours = {"orders": 26, "clicks": 26}

for t, last, rows, avg in q("""
    SELECT table_name, max(loaded_at), arg_max(row_count, loaded_at), avg(row_count)
    FROM load_log GROUP BY 1 ORDER BY 1"""):
    age = (now - last).total_seconds() / 3600
    fresh = "OK   " if age <= sla_hours[t] else "ALERT"
    ratio = rows / avg
    vol = "OK   " if 0.5 <= ratio <= 1.5 else "ALERT"
    print(f"{t:<7} freshness {fresh} {age:5.1f}h old | volume {vol} {rows:>7,} rows = {ratio:4.0%} of average")

# ---- Schema drift check
expected = {"customer_id": "VARCHAR", "name": "VARCHAR", "city": "VARCHAR", "email": "VARCHAR"}
actual = {c: t for c, t, *_ in q("DESCRIBE customers_today")}

for col in expected.keys() - actual.keys():  print(f"ALERT  missing column : {col}")
for col in actual.keys() - expected.keys():  print(f"ALERT  new column     : {col}")
for col in expected.keys() & actual.keys():
    if expected[col] != actual[col]:         print(f"ALERT  type changed   : {col}")

