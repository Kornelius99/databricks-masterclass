"""Deep dive 8 lab: a metadata-driven ingest over six REAL local sources, driven by a control table (SQLite).
Each adapter lands raw data in the 'landing' container and returns (items, new_watermark). The watermark only advances on success.
A volume check flags a source that 'succeeded' with fewer items than its expected minimum."""
import sqlite3, json, time, fnmatch, requests, psycopg, paramiko
from adf_connect import resolve

def control_db(rows):
    db = sqlite3.connect(":memory:")
    db.execute("""CREATE TABLE control (source TEXT PRIMARY KEY, adapter TEXT, config TEXT, watermark TEXT,
                  min_expected INT, last_status TEXT, last_items INT, last_error TEXT)""")
    db.executemany("INSERT INTO control VALUES (?,?,?,?,?,NULL,NULL,NULL)",
                   [(s, a, json.dumps(c), w, m) for s, a, c, w, m in rows])
    return db

def _http():
    h = requests.Session(); h.trust_env = False; return h

def a_postgres(cfg, wm, land):
    p = resolve(cfg)
    with psycopg.connect(host="127.0.0.1", port=p["port"], dbname=p["database"], user=p["username"],
                         password=p["password"], connect_timeout=3) as c:
        rows = c.execute("SELECT trip_id, city, updated_at::text FROM trips WHERE updated_at > %s ORDER BY updated_at", (wm,)).fetchall()
    if rows: land.upload_blob(f"rideops/trips/after_{wm[:10]}.json", json.dumps(rows).encode(), overwrite=True)
    return len(rows), (rows[-1][2] if rows else wm)

def a_sftp(cfg, wm, land):
    p = resolve(cfg); t = paramiko.Transport(("127.0.0.1", p["port"])); t.connect(username=p["user"], password=p["password"])
    sf = paramiko.SFTPClient.from_transport(t)
    new = sorted(f for f in sf.listdir(p["folder"]) if fnmatch.fnmatch(f, p["pattern"]) and f > wm)
    for f in new:
        with sf.open(f"{p['folder']}/{f}") as fh: land.upload_blob(f"partner_sftp/{f}", fh.read(), overwrite=True)
    t.close(); return len(new), (new[-1] if new else wm)

def a_s3(cfg, wm, land):
    p = resolve(cfg); import boto3
    s3 = boto3.client("s3", endpoint_url=p["endpoint"], aws_access_key_id="local", aws_secret_access_key=p["secret"], region_name="eu-west-2")
    objs = sorted(o["Key"] for o in s3.list_objects_v2(Bucket=p["bucket"], Prefix=p["prefix"]).get("Contents", []) if o["Key"] > wm)
    for k in objs: land.upload_blob(f"partner_s3/{k}", s3.get_object(Bucket=p["bucket"], Key=k)["Body"].read(), overwrite=True)
    return len(objs), (objs[-1] if objs else wm)

def a_rest(cfg, wm, land):
    p = resolve(cfg); h = _http()
    tok = h.post(p["token_url"], data={"grant_type": "client_credentials", "client_id": p["client_id"], "client_secret": p["client_secret"]}).json()["access_token"]
    url, n, page = p["url"] + "?page=1", 0, 0
    while url:
        for attempt in range(p.get("retries", 0) + 1):
            r = h.get(url, headers={"Authorization": f"Bearer {tok}"})
            if r.status_code in (429, 500) and attempt < p.get("retries", 0):
                time.sleep(float(r.headers.get("Retry-After", 1))); continue
            break
        if not r.ok: raise RuntimeError(f"HTTP {r.status_code} on {url.split('/v1/')[1]}")
        body = r.json(); page += 1; n += len(body["data"])
        land.upload_blob(f"payments_api/page_{page:03d}.json", json.dumps(body["data"]).encode(), overwrite=True)
        url = p["url"].rsplit("/v1/", 1)[0] + body["next"] if body["next"] else None
        if page >= p.get("max_pages", 99): break
    return n, wm

def a_saas(cfg, wm, land):
    p = resolve(cfg); h = _http(); url, rows = f"{p['base']}/query?deleted=1" + (f"&since={wm}" if wm else ""), []
    while url:
        b = h.get(url).json(); rows += b["records"]; url = p["base"] + b["nextRecordsUrl"] if b["nextRecordsUrl"] else None
    if rows: land.upload_blob(f"crm/accounts_after_{(wm or 'start')[:10]}.json", json.dumps(rows).encode(), overwrite=True)
    return len(rows), max((r["SystemModstamp"] for r in rows), default=wm)

def a_blob_drop(cfg, wm, land_unused):
    p = resolve(cfg); src = p["container_client"]
    new = sorted(b.name for b in src.list_blobs(name_starts_with=p["folder"]) if fnmatch.fnmatch(b.name.split("/")[-1], p["pattern"]) and b.name > wm)
    for n in new: land_unused.upload_blob(f"partner_drop/{n.split('/')[-1]}", src.download_blob(n).readall(), overwrite=True)
    return len(new), (new[-1] if new else wm)

ADAPTERS = {"postgres": a_postgres, "sftp": a_sftp, "s3": a_s3, "rest": a_rest, "saas": a_saas, "blob_drop": a_blob_drop}

def run_all(db, land, only=None, objects=None):
    out = []
    for src, adapter, cfg, wm, mn in db.execute("SELECT source, adapter, config, watermark, min_expected FROM control ORDER BY source").fetchall():
        if only and src not in only: continue
        cfg = json.loads(cfg)
        if objects and src in objects: cfg.update(objects[src])
        t = time.perf_counter()
        try:
            n, new_wm = ADAPTERS[adapter](cfg, wm, land)
            status = "SUCCEEDED" if n >= mn else "SUCCEEDED (VOLUME ALERT)"
            db.execute("UPDATE control SET watermark=?, last_status=?, last_items=?, last_error=NULL WHERE source=?", (new_wm, status, n, src))
            out.append((src, status, n, round(time.perf_counter() - t, 2), ""))
        except Exception as e:
            from adf_connect import _short
            msg = _short(e).split(": ", 1)[1][:80] if ": " in _short(e) else _short(e)
            db.execute("UPDATE control SET last_status='FAILED', last_error=? WHERE source=?", (msg, src))
            out.append((src, "FAILED", None, round(time.perf_counter() - t, 2), msg))
    return out

def show(out):
    for src, st, n, sec, err in out:
        print(f"  {src:12} {st:25} items={str(n):6} {err}")
