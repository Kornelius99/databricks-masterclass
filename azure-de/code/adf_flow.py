"""A small MODEL of ADF control flow for teaching (real ADF runs in Azure; labelled on screen).
- run(): activities with dependsOn conditions (Succeeded / Failed / Completed / Skipped) -> which activities run
- get_metadata(): childItems / exists / lastModified from a real (Azurite) container
- foreach(): sequential vs parallel (batchCount) execution order
- tumbling_windows() vs schedule_runs(): which runs each trigger type creates, including backfill
"""
from datetime import datetime, timedelta
from concurrent.futures import ThreadPoolExecutor
import time, threading

def run(activities, log=None):
    """activities: list of dicts {name, fn, depends: [(name, condition)]}; returns {name: status}."""
    status, out = {}, log if log is not None else []
    pending = list(activities)
    while pending:
        progressed = False
        for a in list(pending):
            deps = a.get("depends", [])
            if any(d not in status for d, _ in deps): continue
            ok = all(status[d] == c or (c == "Completed" and status[d] in ("Succeeded", "Failed")) for d, c in deps)
            if not ok: status[a["name"]] = "Skipped"
            else:
                try: a["fn"](); status[a["name"]] = "Succeeded"
                except Exception as e: status[a["name"]] = "Failed"; out.append(f"{a['name']}: {e}")
            pending.remove(a); progressed = True
        if not progressed: raise RuntimeError("dependency cycle")
    return status

def get_metadata(container_client, folder, fields=("exists", "childItems")):
    names = [b for b in container_client.list_blobs(name_starts_with=folder.rstrip("/") + "/")]
    res = {}
    if "exists" in fields: res["exists"] = bool(names)
    if "childItems" in fields: res["childItems"] = [{"name": b.name.split("/")[-1], "type": "File"} for b in names]
    if "lastModified" in fields: res["lastModified"] = max((b.last_modified for b in names), default=None)
    return res

def foreach(items, fn, is_sequential=True, batch_count=4):
    order = []; lock = threading.Lock()
    def one(x):
        time.sleep(0.02 * (len(items) - items.index(x)))      # later items finish sooner: shows non-deterministic order
        fn(x)
        with lock: order.append(x)
    if is_sequential:
        for x in items: one(x)
    else:
        with ThreadPoolExecutor(batch_count) as pool: list(pool.map(one, items))
    return order

def schedule_runs(start, now, every_hours=24):
    """Schedule trigger: fires from when it's STARTED (published); past times are not backfilled."""
    t, runs = start, []
    while t <= now: runs.append(t); t += timedelta(hours=every_hours)
    return runs

def tumbling_windows(start, now, size_hours=24):
    """Tumbling window trigger: one run per fixed window from startTime, including past windows (backfill)."""
    t, wins = start, []
    while t + timedelta(hours=size_hours) <= now:
        wins.append((t, t + timedelta(hours=size_hours))); t += timedelta(hours=size_hours)
    return wins
