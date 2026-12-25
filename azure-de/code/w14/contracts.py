"""Tiny data-contract checker: schema, constraints, freshness, volume; plus breaking-change classification."""
import yaml, duckdb

def load(path): return yaml.safe_load(open(path))

def check(con, table, c, now):
    out = []
    actual = {r[0]: r[1] for r in con.sql(f"DESCRIBE {table}").fetchall()}
    for col, rule in c["schema"].items():
        if col not in actual: out.append(("schema", f"missing column {col}")); continue
        if actual[col] != rule["type"]: out.append(("schema", f"{col} is {actual[col]}, contract says {rule['type']}")); continue
        q = lambda w: con.sql(f"SELECT count(*) FROM {table} WHERE {w}").fetchall()[0][0]
        if rule.get("required") and (n := q(f"{col} IS NULL")): out.append(("quality", f"{col}: {n} nulls"))
        if rule.get("unique") and (n := con.sql(f"SELECT count(*) - count(DISTINCT {col}) FROM {table}").fetchall()[0][0]): out.append(("quality", f"{col}: {n} duplicates"))
        if "min" in rule and (n := q(f"{col} < {rule['min']}")): out.append(("quality", f"{col}: {n} below {rule['min']}"))
        if "allowed" in rule:
            vals = ",".join(f"'{v}'" for v in rule["allowed"])
            if (n := q(f"{col} NOT IN ({vals})")): out.append(("quality", f"{col}: {n} not in {rule['allowed']}"))
    if c.get("unique_key") and all(k in actual for k in c["unique_key"]):
        key = ", ".join(c["unique_key"])
        if (n := con.sql(f"SELECT count(*) FROM (SELECT {key} FROM {table} GROUP BY {key} HAVING count(*) > 1)").fetchall()[0][0]):
            out.append(("quality", f"key ({key}): {n} duplicated"))
    for col in actual:
        if col not in c["schema"]: out.append(("info", f"new column {col} (not in contract)"))
    if "event_time" in actual:
        lag = con.sql(f"SELECT date_diff('minute', max(event_time), TIMESTAMP '{now}') FROM {table}").fetchall()[0][0]
        if lag > c["sla"]["freshness_hours"] * 60: out.append(("sla", f"freshness: newest event {lag} min old > {c['sla']['freshness_hours']}h"))
    n = con.sql(f"SELECT count(*) FROM {table}").fetchall()[0][0]
    if n < c["sla"]["min_rows_per_day"]: out.append(("sla", f"volume: {n} rows < {c['sla']['min_rows_per_day']}"))
    return out

def classify_change(old, new):
    """Compare two contract versions: what breaks consumers?"""
    res = []
    for col, r in old["schema"].items():
        if col not in new["schema"]: res.append(("BREAKING", f"removed/renamed {col}"))
        elif new["schema"][col]["type"] != r["type"]: res.append(("BREAKING", f"{col} type {r['type']} -> {new['schema'][col]['type']}"))
        elif set(new["schema"][col].get("allowed", [])) - set(r.get("allowed", [])) and r.get("allowed"):
            res.append(("BREAKING?", f"{col} new allowed values {sorted(set(new['schema'][col]['allowed']) - set(r['allowed']))}"))
    for col, r in new["schema"].items():
        if col not in old["schema"]:
            res.append(("BREAKING" if r.get("required") else "non-breaking", f"added {'required' if r.get('required') else 'optional'} {col}"))
    return res
