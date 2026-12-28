"""Run a SQL lesson from the course on DuckDB and print every result, like the video.
Usage:  python run_sql.py 03-sql-for-de/02_select_filter.sql
        python run_sql.py 04-data-modelling/05_scd.sql --star   (lessons 04-08 build the star schema first)
"""
import os, re, sys
here = os.path.dirname(os.path.abspath(__file__))
path = sys.argv[1]; folder = os.path.dirname(os.path.join(here, path))
sys.path.insert(0, folder)
from shop import build, show
db = build()
if "--star" in sys.argv:
    for q in open(os.path.join(folder, "star.sql")).read().split(";"):
        if q.strip(): db.execute(q)
text = open(os.path.join(here, path)).read()
for block in re.split(r"^-- ---- ", text, flags=re.M)[1:]:
    title, _, body = block.partition("\n")
    print(f"\n== {title}")
    stmts = [s for s in body.split(";") if re.sub(r"--.*", "", s).strip()]
    for s in stmts:
        head = re.sub(r"--.*", "", s).strip().split(None, 1)[0].lower()
        if s is stmts[-1] and head in ("select", "with", "from", "describe", "summarize", "pivot", "explain", "table", "values"):
            show(db, s)          # print the result, like the video
        else:
            db.execute(s)
