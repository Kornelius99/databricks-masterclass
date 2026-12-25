"""Module 11: a tiny job runner with the same semantics as Databricks Jobs / ADF dependencies:
depends_on, retries, UPSTREAM_FAILED, and repair runs (re-run only failed tasks + what depends on them)."""
import time

class Task:
    def __init__(self, key, fn, depends_on=(), retries=0):
        self.key, self.fn, self.depends_on, self.retries = key, fn, list(depends_on), retries

def _order(tasks):
    done, out, by = set(), [], {t.key: t for t in tasks}
    while len(out) < len(tasks):
        for t in tasks:
            if t.key not in done and all(d in done for d in t.depends_on):
                out.append(t); done.add(t.key)
    return out

def run_job(tasks, params, previous=None):
    """previous: result of an earlier run -> repair mode (successful tasks are kept, not re-run)."""
    state, log = {}, []
    for t in _order(tasks):
        if previous and previous[t.key]["state"] == "SUCCESS":
            state[t.key] = dict(previous[t.key], state="SUCCESS", note="kept (repair)"); continue
        if any(state[d]["state"] != "SUCCESS" for d in t.depends_on):
            state[t.key] = {"state": "UPSTREAM_FAILED", "attempts": 0, "secs": 0.0, "note": ""}; continue
        attempts, t0, err = 0, time.perf_counter(), None
        while True:
            attempts += 1
            try:
                note = t.fn(params) or ""; err = None; break
            except Exception as e:
                err = f"{type(e).__name__}: {e}"
                if attempts > t.retries: break
                time.sleep(0.2)
        state[t.key] = {"state": "FAILED" if err else "SUCCESS", "attempts": attempts,
                        "secs": time.perf_counter() - t0, "note": err or note}
    return state

def show(result):
    for k, v in result.items():
        print(f"{k:18} {v['state']:15} attempts={v['attempts']}  {v['note']}")
