# Python for Data (pandas) · Module 3: pandas foundations (read, inspect, select, filter)
# The code from the video, in the order it is shown.

# ---- Read a CSV and look at it first
import pandas as pd

orders = pd.read_csv("orders.csv", parse_dates=["order_ts"])
print(orders.shape)
orders.head()

# ---- info(): types and missing values in one view
orders.info()

# ---- Selecting columns
customers = pd.read_csv("customers.csv")

names = customers["first_name"]               # one column -> Series
small = customers[["first_name", "country"]]  # list -> DataFrame
print(type(names).__name__, type(small).__name__)
small.head(3)

# ---- Filtering rows with boolean masks
mask = customers["country"].isin(["India", "UK"]) & (customers["segment"] == "business")

biz = customers.loc[mask, ["customer_id", "first_name", "country"]]
print(len(biz), "rows")
biz.head()

# ---- loc vs iloc
print(customers.loc[0:2, "customer_id":"last_name"])   # by LABEL, end included
print()
print(customers.iloc[0:2, 0:3])                        # by POSITION, end excluded

# ---- New columns and sorting
products = pd.read_csv("products.csv")
products["margin"] = products["unit_price"] - products["unit_cost"]
products["margin_pct"] = (100 * products["margin"] / products["unit_price"]).round(1)

(products
   .sort_values("margin_pct", ascending=False)
   .head(5)[["product_name", "unit_price", "margin", "margin_pct"]])

# ---- Quick profiling with value_counts
print(orders["status"].value_counts())
print()
print(orders["channel"].value_counts(dropna=False, normalize=True).round(3))

