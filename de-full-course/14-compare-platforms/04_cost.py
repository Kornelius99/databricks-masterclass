# Databricks vs Snowflake vs Fabric · How you pay: pay-per-use, job clusters and fixed capacity, calculated live
# The code from the video, in the order it is shown.

# ---- Paid hours per day: a small calculation
for name, busy, runs in [("Spiky: nightly batch", 2, 4), ("Steady: all-day jobs", 20, 1)]:
    paid = {s: round(paid_hours(busy, s, runs=runs), 2) for s in ["pay_per_use", "cluster", "capacity"]}
    print(f"{name:22} busy {busy:>2} h  ->", paid)

