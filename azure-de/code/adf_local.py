"""Teaching helpers for the ADF modules. Labelled on screen as a MODEL: real ADF runs in Azure.
- evaluate(): a small evaluator for a subset of the ADF expression language
- RideOps: a SQLite stand-in for the on-prem SQL Server 'RideOps' database
- copy_activity(): does what a Copy activity does (query source -> write sink) and returns ADF-style output
- lint(): checks pipeline JSON references, like a CI step would
"""
import re, json, sqlite3, os, io, csv, time
from datetime import datetime, timedelta, timezone

# ---------------- expressions ----------------
def _fmt(dt, f):
    m = {"yyyy": "%Y", "MM": "%m", "dd": "%d", "HH": "%H", "mm": "%M", "ss": "%S"}
    out = f
    for k, v in m.items(): out = out.replace(k, v)
    return dt.strftime(out)

def _dt(v): return v if isinstance(v, datetime) else datetime.fromisoformat(str(v).replace("Z", "+00:00"))

FUNCS = {
    "concat": lambda *a: "".join(str(x) for x in a),
    "formatDateTime": lambda v, f="yyyy-MM-ddTHH:mm:ss": _fmt(_dt(v), f),
    "addDays": lambda v, n, f=None: (_dt(v) + timedelta(days=int(n))).isoformat() if not f else _fmt(_dt(v) + timedelta(days=int(n)), f),
    "addHours": lambda v, n: (_dt(v) + timedelta(hours=int(n))).isoformat(),
    "toUpper": lambda s: str(s).upper(), "toLower": lambda s: str(s).lower(),
    "equals": lambda a, b: a == b, "greater": lambda a, b: a > b,
    "if": lambda c, a, b: a if c else b, "coalesce": lambda *a: next((x for x in a if x not in (None, "")), None),
    "string": lambda v: str(v), "int": lambda v: int(v), "length": lambda v: len(v),
    "startOfDay": lambda v: _dt(v).replace(hour=0, minute=0, second=0, microsecond=0).isoformat(),
    "replace": lambda s, a, b: str(s).replace(a, b),
}

class Ctx:
    def __init__(self, params=None, trigger_time=None, outputs=None, now=None, pipeline_name="pl", run_id="run-0001"):
        self.params = params or {}; self.trigger_time = trigger_time; self.outputs = outputs or {}
        self.now = now or datetime(2026, 12, 15, 2, 0, tzinfo=timezone.utc); self.pipeline_name = pipeline_name; self.run_id = run_id

TOK = re.compile(r"\s*(?:('(?:[^']|'')*')|(-?\d+)|([A-Za-z_][A-Za-z0-9_]*)|(.))")

def _tokens(s):
    for m in TOK.finditer(s):
        if m.group(0).strip() == "": continue
        yield m.groups()

def _parse(s, ctx):
    toks = list(_tokens(s)); pos = [0]
    def peek(): return toks[pos[0]] if pos[0] < len(toks) else (None, None, None, None)
    def take(): t = peek(); pos[0] += 1; return t
    def expr():
        st, num, name, op = take()
        if st is not None: val = st[1:-1].replace("''", "'")
        elif num is not None: val = int(num)
        elif name is not None:
            if peek()[3] == "(":
                take(); args = []
                while peek()[3] != ")":
                    args.append(expr())
                    if peek()[3] == ",": take()
                take()
                val = call(name, args)
            else: raise SyntaxError(name)
        else: raise SyntaxError(op)
        while peek()[3] == ".":
            take(); prop = take()[2]
            val = val[prop] if isinstance(val, dict) else getattr(val, prop)
        return val
    def call(name, args):
        if name == "pipeline": return {"parameters": ctx.params, "Pipeline": ctx.pipeline_name, "RunId": ctx.run_id,
                                        "TriggerTime": ctx.now.isoformat()}
        if name == "trigger": return {"scheduledTime": ctx.trigger_time.isoformat() if ctx.trigger_time else None,
                                      "outputs": {"windowStartTime": ctx.params.get("_ws"), "windowEndTime": ctx.params.get("_we")}}
        if name == "activity": return {"output": ctx.outputs[args[0]]}
        if name == "utcNow": return ctx.now.isoformat() if not args else _fmt(ctx.now, args[0])
        return FUNCS[name](*args)
    v = expr()
    if pos[0] != len(toks): raise SyntaxError("trailing input")
    return v

def evaluate(value, ctx):
    """'@expr' -> typed value. 'text @{expr} text' -> string interpolation. Plain text -> as is."""
    if isinstance(value, str) and value.startswith("@") and not value.startswith("@{"):
        return _parse(value[1:], ctx)
    if isinstance(value, str) and "@{" in value:
        return re.sub(r"@\{(.*?)\}", lambda m: str(_parse(m.group(1), ctx)), value)
    return value

# ---------------- the 'on-prem' source ----------------
def rideops_db(path="/var/tmp/rideops.db"):
    import rideflow
    if os.path.exists(path): os.remove(path)
    db = sqlite3.connect(path)
    rows = rideflow.trips()
    cols = ["trip_id", "rider_id", "driver_id", "city", "requested_at", "status", "distance_km", "fare_gbp", "updated_at", "tip_gbp"]
    db.execute(f"create table trips ({', '.join(cols)})")
    db.executemany(f"insert into trips values ({','.join('?' * len(cols))})", [[r.get(c) for c in cols] for r in rows])
    db.execute("create table drivers (driver_id, city, joined_date, vehicle, rating)")
    db.executemany("insert into drivers values (?,?,?,?,?)", [list(d.values()) for d in rideflow.drivers()])
    db.commit(); return db

# ---------------- copy activity ----------------
def copy_activity(db, query, container_client, sink_path):
    t0 = time.perf_counter()
    cur = db.execute(query); cols = [c[0] for c in cur.description]; rows = cur.fetchall()
    buf = io.StringIO(); w = csv.writer(buf); w.writerow(cols); w.writerows(rows)
    data = buf.getvalue().encode()
    container_client.upload_blob(sink_path, data, overwrite=True)
    return {"rowsRead": len(rows), "rowsCopied": len(rows), "dataRead": len(data), "dataWritten": len(data),
            "copyDuration": round(time.perf_counter() - t0, 2), "sinkPath": sink_path, "executionDetails": [{"status": "Succeeded"}]}

# ---------------- lint ----------------
def lint(folder):
    """Checks every pipeline: referenced datasets / linked services exist, dependsOn points at real activities, no plain-text secrets."""
    objs = {}
    for root, _, files in os.walk(folder):
        for f in files:
            if f.endswith(".json"):
                o = json.load(open(os.path.join(root, f))); objs[o["name"]] = (os.path.basename(root), o)
    problems = []
    for name, (kind, o) in objs.items():
        txt = json.dumps(o)
        for ref in re.findall(r'"referenceName": "([^"]+)"', txt):
            if ref not in objs and not ref.startswith("ir-"): problems.append(f"{name}: references missing '{ref}'")
        if kind == "pipeline":
            acts = {a["name"] for a in o["properties"]["activities"]}
            for a in o["properties"]["activities"]:
                for dep in a.get("dependsOn", []):
                    if dep["activity"] not in acts: problems.append(f"{name}/{a['name']}: dependsOn unknown '{dep['activity']}'")
        if re.search(r'"password":\s*"[^"@]', txt) or re.search(r"(?i)accountkey=", txt):
            problems.append(f"{name}: plain-text secret")
    return len(objs), problems

# ---------------- Module 5: metadata-driven ingestion (MODEL of Lookup -> ForEach -> Copy -> update watermark) ----------------
def control_db(path="/var/tmp/control.db"):
    if os.path.exists(path): os.remove(path)
    c = sqlite3.connect(path)
    c.execute("""create table ingest_control (table_name text primary key, load_type text, watermark_col text,
                 last_watermark text, key_col text, enabled int, priority int)""")
    c.executemany("insert into ingest_control values (?,?,?,?,?,?,?)", [
        ("trips", "incremental", "updated_at", "1900-01-01 00:00:00", "trip_id", 1, 1),
        ("drivers", "full", None, None, "driver_id", 1, 2),
        ("riders", "full", None, None, "rider_id", 1, 2),
        ("cities", "full", None, None, "city", 1, 3),
        ("promo_codes", "full", None, None, "code", 0, 9)])
    c.commit(); return c

def add_source_tables(db):
    import rideflow
    db.execute("create table riders (rider_id, email, phone, home_city, signup_date)")
    db.executemany("insert into riders values (?,?,?,?,?)", [list(r.values()) for r in rideflow.riders()])
    db.execute("create table cities (city, region, surge_cap)")
    db.executemany("insert into cities values (?,?,?)", [(c, "Scotland" if c == "Glasgow" else "England", 2.5) for c in rideflow.CITIES])
    db.commit()

def run_ingest(src, ctl, container, run_date, run_id, fail_table=None, lookback_minutes=0, log=None):
    """One pipeline run. Watermark advances ONLY after that table's copy succeeded."""
    out = []
    rows = ctl.execute("select table_name, load_type, watermark_col, last_watermark from ingest_control where enabled=1 order by priority").fetchall()
    for t, kind, wcol, last in rows:                                   # ForEach (sequential here for readable output)
        folder = f"sqlserver/{t}/ingest_date={run_date}"
        try:
            if t == fail_table: raise ConnectionError("SqlFailedToConnect: timeout after 30s")
            if kind == "full":
                q = f"select * from {t}"; name = f"{folder}/{t}.csv"; new_wm = None
            else:
                new_wm = src.execute(f"select max({wcol}) from {t}").fetchone()[0]
                lo = (datetime.fromisoformat(last) - timedelta(minutes=lookback_minutes)).strftime("%Y-%m-%d %H:%M:%S")
                q = f"select * from {t} where {wcol} > '{lo}' and {wcol} <= '{new_wm}'"; name = f"{folder}/{t}_{run_id}.csv"
            r = copy_activity(src, q, container, name)
            if new_wm:
                ctl.execute("update ingest_control set last_watermark=? where table_name=?", (new_wm, t)); ctl.commit()
            out.append((t, kind, "Succeeded", r["rowsCopied"], new_wm or "-"))
        except Exception as e:
            out.append((t, kind, "Failed", 0, str(e)[:38]))
    return out

def show_runs(res):
    for t, k, s, n, w in res: print(f"{t:8} {k:11} {s:9} rows={n:<6} watermark={w}")
