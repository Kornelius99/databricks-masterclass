# Python for Data Engineering · Module 6: SQL from Python: connections, parameters, SQL injection, idempotent loads
# The code from the video, in the order it is shown.

# ---- Connect and create a table
import duckdb
con = duckdb.connect("shop.duckdb")
con.execute("""create table if not exists orders (
    order_id bigint primary key, order_date date, customer_id varchar,
    product_id varchar, quantity int, unit_price double)""")
con.execute("select table_name from information_schema.tables").fetchall()

# ---- Parameters, never f-strings
user_input = "C004' or '1'='1"
unsafe = f"select count(*) from orders where customer_id = '{user_input}'"
print("unsafe SQL:", unsafe)
print("safe:", con.execute("select count(*) from orders where customer_id = ?", [user_input]).fetchone())

# ---- Load one day: delete + insert in a transaction
def load_day(con, df, day):
    part = df[df["order_date"] == day]
    con.execute("begin")
    con.execute("delete from orders where order_date = ?", [day])
    con.register("part", part)
    con.execute("""
        insert into orders
        select order_id::bigint, order_date::date, trim(customer_id),
               product_id, quantity::int, unit_price::double
        from part where unit_price <> 'n/a'""")
    con.execute("commit")
    return con.execute("select count(*) from orders where order_date = ?", [day]).fetchone()[0]

print("loaded:", load_day(con, df, "2026-12-01"))

# ---- Run it again: still the same
for day in ["2026-12-01", "2026-12-01", "2026-12-02", "2026-12-03"]:
    print(day, load_day(con, df, day))
con.execute("select count(*), count(distinct order_id) from orders").fetchone()

