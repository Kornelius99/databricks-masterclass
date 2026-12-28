# Data Engineering System Design · Module 7: Design round 3: clickstream analytics at scale (sessions, funnels, unique users)
# The code from the video, in the order it is shown.

# ---- Sessionisation: 30 minutes of inactivity
rows = con.execute("""
  WITH gaps AS (
    SELECT *, CASE WHEN ts - lag(ts) OVER w > INTERVAL 30 MINUTE
                     OR lag(ts) OVER w IS NULL THEN 1 ELSE 0 END AS new_session
    FROM clicks WINDOW w AS (PARTITION BY user_id ORDER BY ts))
  SELECT user_id, sum(new_session) OVER (PARTITION BY user_id ORDER BY ts), strftime(ts, '%H:%M'), page
  FROM gaps ORDER BY user_id, ts""").fetchall()
for u, sess, t, page in rows:
    print(f"{u}  session {sess}  {t}  {page}")

# ---- Unique users: exact vs HyperLogLog
import time
t = time.time(); exact = con.execute("SELECT count(DISTINCT user_id) FROM big").fetchone()[0]; te = time.time() - t
t = time.time(); approx = con.execute("SELECT approx_count_distinct(user_id) FROM big").fetchone()[0]; ta = time.time() - t
print(f"exact  : {exact:>10,}")
print(f"approx : {approx:>10,}  error {abs(approx - exact) / exact:.2%}")

