# Python for Data (pandas) · Module 6: Dates, time series, rolling metrics and cohorts
# The code from the video, in the order it is shown.

# ---- The .dt accessor: parts of a timestamp
ts = facts["order_ts"]
parts = pd.DataFrame({
    "ts": ts, "date": ts.dt.date, "month": ts.dt.to_period("M"),
    "weekday": ts.dt.day_name(), "hour": ts.dt.hour,
    "week_start": ts.dt.to_period("W").dt.start_time.dt.date})
parts.head(4)

# ---- Group by weekday (and sort it properly)
by_day = (facts.groupby([ts.dt.dayofweek, ts.dt.day_name()])["order_value"]
               .sum().round(0))
by_day.index.names = ["dow", "weekday"]
by_day

# ---- resample: monthly revenue, month over month
monthly = (facts.set_index("order_ts")
                .resample("MS")["order_value"].sum()
                .to_frame("revenue").round(0))
monthly["mom_pct"] = (100 * monthly["revenue"].pct_change()).round(1)
monthly["rolling_3m"] = monthly["revenue"].rolling(3).mean().round(0)
monthly.tail(6)

# ---- Gaps: groupby skips missing days, resample doesn't
by_date = facts.groupby(facts["order_ts"].dt.date).size()
by_day = facts.set_index("order_ts").resample("D").size()

print("groupby days: ", len(by_date))
print("resample days:", len(by_day))
print(by_day[by_day == 0])

# ---- shift and diff: compare with the previous row
daily = by_day.to_frame("orders")
daily["prev_day"] = daily["orders"].shift(1)
daily["change"] = daily["orders"].diff()
daily["same_day_last_week"] = daily["orders"].shift(7)
daily.loc["2025-11-24":"2025-11-30"]

# ---- Time zones: store UTC, convert for display
t = pd.Timestamp("2025-03-30 01:30")          # naive: no time zone!
utc = t.tz_localize("UTC")

print(utc)
print(utc.tz_convert("Europe/London"), "(clocks changed that night)")
print(utc.tz_convert("Asia/Kolkata"))
print(utc.tz_convert("America/New_York"))

# ---- Cohort retention in a few lines
f = facts.assign(month=facts["order_ts"].dt.to_period("M"))
f["cohort"] = f.groupby("customer_id")["month"].transform("min")
f["age"] = ((f["month"].dt.year - f["cohort"].dt.year) * 12
            + (f["month"].dt.month - f["cohort"].dt.month))

counts = f.groupby(["cohort", "age"])["customer_id"].nunique().unstack()
retention = (100 * counts.div(counts[0], axis=0)).round(0)
retention.iloc[:6, :6]

