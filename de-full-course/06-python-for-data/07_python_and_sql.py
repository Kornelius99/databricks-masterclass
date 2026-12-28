# Python for Data (pandas) · Module 7: Python + SQL (SQLAlchemy, parameters, push-down, DuckDB)
# The code from the video, in the order it is shown.

# ---- Connect with SQLAlchemy (secrets from the environment)
import os
import sqlalchemy as sa
import pandas as pd

engine = sa.create_engine(os.environ["SHOPFLOW_DB_URL"])

with engine.connect() as conn:
    version = conn.execute(sa.text("SELECT version()")).scalar()
print(version[:30])

# ---- read_sql: query results straight into a DataFrame
query = sa.text("""
    SELECT country, count(*) AS customers
    FROM shop.customers
    WHERE segment = :segment
    GROUP BY country
    ORDER BY customers DESC, country
""")
df = pd.read_sql(query, engine, params={"segment": "business"})
df.head()

# ---- SQL injection: why f-strings in SQL are dangerous
user_input = "x' OR '1'='1"

unsafe = f"SELECT count(*) FROM shop.customers WHERE email = '{user_input}'"
print(unsafe)
print("f-string:  ", pd.read_sql(unsafe, engine).iloc[0, 0], "rows matched")

safe = sa.text("SELECT count(*) FROM shop.customers WHERE email = :email")
print("parameter: ", pd.read_sql(safe, engine, params={"email": user_input}).iloc[0, 0], "rows matched")

# ---- Push work down: let the database aggregate
t0 = time.perf_counter()
everything = pd.read_sql("SELECT * FROM shop.events_big", engine)
pulled = everything.groupby("event_type")["amount"].sum()
t_pull = time.perf_counter() - t0

t0 = time.perf_counter()
pushed = pd.read_sql("""SELECT event_type, sum(amount) AS amount
                        FROM shop.events_big GROUP BY event_type""", engine)
t_push = time.perf_counter() - t0

print(f"pull 2M rows, then pandas: {t_pull:5.2f}s  ({everything.memory_usage(deep=True).sum()/1e6:.0f} MB in RAM)")
print(f"aggregate in the database: {t_push:5.2f}s  ({len(pushed)} rows transferred)")

# ---- Too big for memory? Read in chunks
totals = {}
n_rows = 0
for chunk in pd.read_sql("SELECT event_type, amount FROM shop.events_big",
                         engine, chunksize=500_000):
    n_rows += len(chunk)
    for k, v in chunk.groupby("event_type")["amount"].sum().items():
        totals[k] = totals.get(k, 0) + v
print(f"{n_rows:,} rows processed in chunks")
print(totals)

# ---- Write back: to_sql into a staging table
summary = pd.read_sql("""
    SELECT customer_id, count(*) AS orders, round(sum(order_value), 2) AS revenue
    FROM shop.order_facts GROUP BY customer_id""", engine)
summary["loaded_at"] = pd.Timestamp.now(tz="UTC")

summary.to_sql("customer_summary_stage", engine, schema="analytics",
               if_exists="replace", index=False, chunksize=1000, method="multi")
print(pd.read_sql("SELECT count(*) AS n FROM analytics.customer_summary_stage", engine))

# ---- Upsert from staging inside a transaction
ddl_and_merge = """
CREATE TABLE IF NOT EXISTS analytics.customer_summary (
    customer_id int PRIMARY KEY, orders int, revenue numeric, loaded_at timestamptz);
INSERT INTO analytics.customer_summary
SELECT customer_id, orders, revenue, loaded_at FROM analytics.customer_summary_stage
ON CONFLICT (customer_id) DO UPDATE
   SET orders = EXCLUDED.orders, revenue = EXCLUDED.revenue,
       loaded_at = EXCLUDED.loaded_at;
"""
for run in (1, 2):                       # run twice: same row count
    with engine.begin() as conn:         # commit on success, rollback on error
        conn.execute(sa.text(ddl_and_merge))
    n = pd.read_sql("SELECT count(*) FROM analytics.customer_summary", engine).iloc[0, 0]
    print(f"run {run}: {n} rows")

# ---- DuckDB: SQL on files and DataFrames, no server
import duckdb

top = duckdb.sql("""
    SELECT p.category, round(sum(i.quantity * p.unit_price), 0) AS gross
    FROM 'order_items.csv' i
    JOIN 'products.csv' p USING (product_id)
    GROUP BY 1 ORDER BY 2 DESC
""").df()
print(top)
print(duckdb.sql("SELECT count(*) AS big_customers FROM summary WHERE revenue > 5000").df())

