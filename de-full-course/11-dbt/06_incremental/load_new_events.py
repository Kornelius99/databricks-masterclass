"""Simulate the loader's next batch: new events, late arrivals, and re-sent duplicates."""
import duckdb, random
from datetime import timedelta
random.seed(42)
con = duckdb.connect("shopflow.duckdb")
max_id, max_ts = con.sql("select max(event_id), max(event_ts) from raw.web_events").fetchall()[0]
types = ["page_view"] * 8 + ["add_to_cart", "checkout"]
rows = []
for i in range(1200):                      # 1) new events: the next 24 hours
    rows.append((max_id + 1 + i, random.choice([None, random.randint(1, 500)]),
                 max_ts + timedelta(minutes=random.randint(1, 24 * 60)), random.choice(types)))
for i in range(30):                        # 2) late events: happened up to 36h BEFORE max_ts,
    rows.append((max_id + 1201 + i, random.randint(1, 500),   # but only arrive now (mobile offline)
                 max_ts - timedelta(minutes=random.randint(10, 36 * 60)), "page_view"))
con.executemany("insert into raw.web_events values (?, ?, ?, ?)", rows)
# 3) duplicates: the source re-sends 25 events from the last day (at-least-once delivery)
con.sql(f"""insert into raw.web_events select * from raw.web_events
            where event_ts > timestamp '{max_ts}' - interval 1 day and event_id <= {max_id}
            order by event_id limit 25""")
print("raw.web_events now:", con.sql("select count(*), count(distinct event_id) from raw.web_events").fetchall()[0])
