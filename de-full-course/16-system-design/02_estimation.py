# Data Engineering System Design · Module 2: Back-of-envelope estimation for data systems: volume, storage, throughput, compute and cost
# The code from the video, in the order it is shown.

# ---- Example: a food-delivery app's events
users_daily  = 5_000_000      # daily active users
events_each  = 40             # app events per user per day
event_bytes  = 1_000          # ~1 KB JSON
peak_factor  = 5

events_day = users_daily * events_each
avg_per_s  = events_day / 86_400
print(f"events/day   : {events_day:,}")
print(f"average      : {avg_per_s:,.0f} events/s")
print(f"peak (x{peak_factor})    : {avg_per_s * peak_factor:,.0f} events/s")
print(f"raw JSON/day : {h(events_day * event_bytes)}")

# ---- Storage over time
raw_day     = events_day * event_bytes
parquet_day = raw_day / 7                     # ~7x compression
for label, days in (("1 month", 30), ("1 year", 365), ("3 years", 3 * 365)):
    print(f"{label:<8} raw JSON {h(raw_day * days):>9}  | parquet {h(parquet_day * days):>9}")

# ---- Compute: how long does a daily job take?
scan_bytes   = parquet_day * 30          # a 30-day rolling metric
mb_per_core  = 75 * MB                   # Parquet scan per core per second
for cores in (8, 32, 128):
    minutes = scan_bytes / (mb_per_core * cores) / 60
    print(f"{cores:>4} cores -> {minutes:5.1f} min to scan {h(scan_bytes)}")

# ---- Cost: batch vs always-on streaming
node_hour = 0.60                          # $ per node-hour, example rate
batch     = 4 * 1.0 * 30 * node_hour      # 4 nodes, 1 hour a day
streaming = 4 * 24  * 30 * node_hour      # 4 nodes, always on
storage   = parquet_day * 365 / TB * 23   # $ per month after a year
print(f"batch compute     : ${batch:>8,.0f} / month")
print(f"streaming compute : ${streaming:>8,.0f} / month  ({streaming / batch:.0f}x)")
print(f"storage (1 year)  : ${storage:>8,.0f} / month")

