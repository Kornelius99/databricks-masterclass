"""Copy the raw CSV exports into the warehouse, unchanged: schema raw."""
import duckdb

con = duckdb.connect("shopflow.duckdb")
con.sql("create schema if not exists raw")
for table in ["customers", "orders", "order_items", "products", "web_events"]:
    con.sql(f"""
        create or replace table raw.{table} as
        select * from read_csv('raw_data/{table}.csv')
    """)
    n = con.sql(f"select count(*) from raw.{table}").fetchall()[0][0]
    print(f"raw.{table:<12} {n:>6} rows")
con.close()
