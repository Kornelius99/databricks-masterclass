# Python for Data (pandas) · Module 4: groupby, merge (joins) and pivot tables
# The code from the video, in the order it is shown.

# ---- merge = JOIN (and validate it!)
lines = items.merge(products, on="product_id", how="left",
                    validate="many_to_one")
lines["revenue"] = (lines["quantity"] * lines["unit_price"]
                    * (1 - lines["discount_pct"]))
print(items.shape, "->", lines.shape)
lines[["order_id", "product_name", "quantity", "unit_price", "revenue"]].head()

# ---- groupby + agg: named aggregations
by_category = (lines
    .groupby("category")
    .agg(revenue=("revenue", "sum"),
         units=("quantity", "sum"),
         orders=("order_id", "nunique"))
    .sort_values("revenue", ascending=False)
    .round(0))
by_category

# ---- The join trap: fan-out doubles your numbers
completed = orders[orders["status"] == "completed"]
print("completed orders:", len(completed))

joined = completed.merge(items, on="order_id")      # one row per LINE now
print("rows after join: ", len(joined))
print("WRONG count:     ", joined["order_id"].count())
print("RIGHT count:     ", joined["order_id"].nunique())

# ---- Aggregate first, then join
order_value = (lines.groupby("order_id", as_index=False)
                    .agg(order_value=("revenue", "sum")))

facts = (orders.merge(order_value, on="order_id", how="left",
                      validate="one_to_one")
               .merge(customers[["customer_id", "country", "segment"]],
                      on="customer_id", how="left", validate="many_to_one"))
facts = facts[facts["status"] == "completed"]
print(len(facts), round(facts["order_value"].sum(), 2))
facts.head(3)

# ---- Find unmatched rows with indicator=True
check = customers.merge(orders[["customer_id"]].drop_duplicates(),
                        on="customer_id", how="left", indicator=True)
print(check["_merge"].value_counts())

never_ordered = check[check["_merge"] == "left_only"]
print("customers with no orders:", len(never_ordered))

# ---- transform: group totals on every row
facts["country_revenue"] = facts.groupby("country")["order_value"].transform("sum")
facts["share_pct"] = (100 * facts["order_value"] / facts["country_revenue"]).round(3)

facts[["order_id", "country", "order_value", "country_revenue", "share_pct"]].head()

# ---- Top N per group
(facts.sort_values("order_value", ascending=False)
      .groupby("country")
      .head(1)
      [["country", "order_id", "order_value"]])

# ---- pivot_table: rows × columns
f25 = facts[facts["order_ts"].dt.year == 2025].copy()
f25["quarter"] = f25["order_ts"].dt.to_period("Q").astype(str)

f25.pivot_table(index="country", columns="quarter",
                values="order_value", aggfunc="sum").round(0)

# ---- melt: wide back to long
wide = f25.pivot_table(index="country", columns="quarter",
                       values="order_value", aggfunc="sum").round(0)
long = wide.reset_index().melt(id_vars="country", var_name="quarter",
                               value_name="revenue")
print(wide.shape, "->", long.shape)
long.head(4)

