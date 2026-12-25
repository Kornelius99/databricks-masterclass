"""D2 helpers that must live in a module (multiprocessing workers can't be defined in slide code)."""
import time, psycopg
from multiprocessing import Pool

def _copy(args):
    url, table, col, lo, hi, path = args; n = 0
    with psycopg.connect(url) as c, c.cursor() as cur, open(path, "wb") as f:
        with cur.copy(f"COPY (SELECT * FROM {table} WHERE {col} BETWEEN {lo} AND {hi}) TO STDOUT WITH CSV") as cp:
            for d in cp: f.write(d); n += len(d)
    return n

def partitioned_copy(url, table, col, partitions, out_dir):
    """What ADF's 'dynamic range' partition option does: split [min, max] of a column into N ranges, copy each in parallel."""
    with psycopg.connect(url) as c:
        lo, hi = c.execute(f"SELECT min({col}), max({col}) FROM {table}").fetchone()
    step = (hi - lo + 1) // partitions
    parts = [(url, table, col, lo + i * step, (lo + (i + 1) * step - 1) if i < partitions - 1 else hi,
              f"{out_dir}/part_{i:02d}.csv") for i in range(partitions)]
    t = time.time()
    with Pool(partitions) as p: sizes = p.map(_copy, parts)
    return time.time() - t, sum(sizes), [(a[3], a[4]) for a in parts]
