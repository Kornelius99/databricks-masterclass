# Python for Data (pandas) · Module 11: pandas interview problems and next steps
# The code from the video, in the order it is shown.

# ---- Nth highest per group (second-largest order)
facts["rank"] = (facts.groupby("customer_id")["order_value"]
                      .rank(method="dense", ascending=False))
second = facts[facts["rank"] == 2]
print(second.sort_values("customer_id")[["customer_id", "order_id", "order_value"]].head(3))

n_orders = facts.groupby("customer_id").size()
print("customers with only one order:", (n_orders < 2).sum())

# ---- Sessionise events (30-minute gap)
clicks = pd.DataFrame({
    "user": ["a", "a", "a", "a", "b", "b", "a"],
    "ts": pd.to_datetime(["09:00", "09:10", "09:55", "10:05", "09:00", "11:00", "10:20"], format="%H:%M")})

clicks = clicks.sort_values(["user", "ts"])
gap = clicks.groupby("user")["ts"].diff()
clicks["new_session"] = gap.isna() | (gap > pd.Timedelta(minutes=30))
clicks["session"] = clicks.groupby("user")["new_session"].cumsum()
clicks.assign(ts=clicks["ts"].dt.strftime("%H:%M"), gap=gap)

# ---- Streaks: consecutive days (gaps and islands)
days = (facts.assign(day=facts["order_ts"].dt.normalize())
             [["customer_id", "day"]].drop_duplicates()
             .sort_values(["customer_id", "day"]))
days["island"] = days["day"] - pd.to_timedelta(
    days.groupby("customer_id").cumcount(), unit="D")

streaks = (days.groupby(["customer_id", "island"]).size()
               .rename("streak_days").reset_index()
               .sort_values("streak_days", ascending=False))
streaks.head(3)

# ---- Forward fill and as-of joins
prices = pd.DataFrame({"product_id": [1, 1, 1],
    "valid_from": pd.to_datetime(["2024-01-01", "2024-06-01", "2025-01-01"]),
    "price": [25.0, 27.0, 29.0]})
sales = pd.DataFrame({"product_id": [1, 1, 1],
    "sold_at": pd.to_datetime(["2024-03-15", "2024-12-31", "2025-02-01"])})

pd.merge_asof(sales.sort_values("sold_at"), prices.sort_values("valid_from"),
              left_on="sold_at", right_on="valid_from", by="product_id")

