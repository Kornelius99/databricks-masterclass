# Python for Data Engineering · Module 4: pandas for data engineers: types, cleaning, dedupe, joins, aggregation
# The code from the video, in the order it is shown.

# ---- Read with dtype=str, then convert on purpose
import pandas as pd, glob
df = pd.concat([pd.read_csv(f, dtype=str).assign(_source_file=f.split("/")[-1])
                for f in sorted(glob.glob("landing/orders_*.csv"))], ignore_index=True)
print(df.shape)
df.head(4)

# ---- Clean: strip, convert, coerce
df["customer_id"] = df["customer_id"].str.strip().replace("", pd.NA)
df["order_id"]    = pd.to_numeric(df["order_id"], errors="coerce").astype("Int64")
df["quantity"]    = pd.to_numeric(df["quantity"], errors="coerce").astype("Int64")
df["unit_price"]  = pd.to_numeric(df["unit_price"], errors="coerce")
df["order_date"]  = pd.to_datetime(df["order_date"], format="%Y-%m-%d", errors="coerce")
df.isna().sum()

# ---- Deduplicate
before = len(df)
df = df.drop_duplicates(subset=[c for c in df.columns if c != "_source_file"])
print(before, "->", len(df), "rows;", df["order_id"].duplicated().sum(), "duplicate order ids left")

# ---- Join: merge with validate
import json
cust = pd.json_normalize([json.loads(l) for l in open("landing/customers.jsonl")], sep="_")
before = len(df)
df = df.merge(cust[["customer_id", "city"]], on="customer_id", how="left", validate="many_to_one")
print(before, "->", len(df), "rows; no city:", df["city"].isna().sum())

# ---- Aggregate
ok = df[(df["quantity"] > 0) & df["unit_price"].notna() & df["order_date"].notna()].copy()
ok["amount"] = ok["quantity"] * ok["unit_price"]
(ok.groupby([ok["order_date"].dt.date, "city"], as_index=False)
   .agg(orders=("order_id", "nunique"), revenue=("amount", "sum"))
   .sort_values(["order_date", "revenue"], ascending=[True, False]).head(8))

