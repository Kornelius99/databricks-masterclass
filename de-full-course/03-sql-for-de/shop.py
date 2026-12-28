"""The 'shop' dataset for SQL for Data Engineering. Deterministic (seeded); built fresh in DuckDB for every module.
Realistic mess on purpose: duplicate events, NULLs, late rows, a customer who moves city, a cancelled status."""
import random, datetime as dt
import duckdb

def show(db, sql, n=12):
    cur = db.execute(sql); cols = [c[0] for c in cur.description]; rows = cur.fetchmany(n)
    fmt = lambda v: "NULL" if v is None else f"{v:,}" if isinstance(v, int) and not isinstance(v, bool) else f"{v:,.2f}" if isinstance(v, float) or type(v).__name__ == "Decimal" else str(v)
    cells = [cols] + [[fmt(v) for v in r] for r in rows]
    w = [max(len(r[i]) for r in cells) for i in range(len(cols))]
    line = "+" + "+".join("-" * (x + 2) for x in w) + "+"
    print(line)
    for k, r in enumerate(cells):
        print("| " + " | ".join(c.rjust(w[i]) if k and c.replace(",", "").replace(".", "").lstrip("-").isdigit() else c.ljust(w[i]) for i, c in enumerate(r)) + " |")
        if k == 0: print(line)
    print(line)

CITIES = [("London", "UK"), ("Leeds", "UK"), ("Berlin", "DE"), ("Munich", "DE"), ("Pune", "IN"), ("Hyderabad", "IN"), ("Austin", "US"), ("Boston", "US")]
PRODUCTS = [("Keyboard", "Electronics", 49.0), ("Mouse", "Electronics", 19.5), ("Monitor", "Electronics", 189.0), ("USB cable", "Electronics", 7.5),
            ("Desk lamp", "Home", 34.0), ("Mug", "Home", 9.0), ("Chair", "Home", 149.0), ("Notebook", "Stationery", 4.5),
            ("Pen pack", "Stationery", 6.0), ("Backpack", "Bags", 59.0), ("Laptop sleeve", "Bags", 24.0), ("Headphones", "Electronics", 79.0)]

def build():
    r = random.Random(42)
    db = duckdb.connect()
    db.execute("create schema raw")
    cust = []
    for i in range(1, 501):
        city, country = CITIES[r.randrange(len(CITIES))]
        email = None if r.random() < 0.04 else f"user{i}@mail.com"
        signup = dt.date(2025, 1, 1) + dt.timedelta(days=r.randrange(600))
        cust.append((f"C{i:04d}", f"Customer {i}", email, city, country, signup))
    db.execute("create table raw.customers (customer_id varchar, name varchar, email varchar, city varchar, country varchar, signup_date date)")
    db.executemany("insert into raw.customers values (?,?,?,?,?,?)", cust)
    db.execute("create table raw.products (product_id int, product_name varchar, category varchar, price decimal(10,2))")
    db.executemany("insert into raw.products values (?,?,?,?)", [(i + 1, *p) for i, p in enumerate(PRODUCTS)])
    orders, items = [], []
    oid = 1000
    d0 = dt.date(2026, 11, 1)
    for day in range(30):
        date = d0 + dt.timedelta(days=day)
        for _ in range(r.randint(55, 95)):
            oid += 1
            c = f"C{r.randint(1, 480):04d}"                         # customers 481-500 never order
            st = r.choices(["delivered", "shipped", "placed", "cancelled"], [70, 15, 8, 7])[0]
            ts = dt.datetime(date.year, date.month, date.day, r.randrange(24), r.randrange(60))
            loaded = ts + dt.timedelta(hours=r.choice([1, 1, 1, 2, 3]) if r.random() > 0.03 else 50)   # 3% arrive ~2 days late
            orders.append((oid, c, ts, st, loaded))
            for _ in range(r.choices([1, 2, 3, 4], [50, 30, 15, 5])[0]):
                p = r.randrange(len(PRODUCTS))
                items.append((oid, p + 1, r.choices([1, 2, 3], [75, 20, 5])[0], PRODUCTS[p][2]))
    db.execute("create table raw.orders (order_id int, customer_id varchar, order_ts timestamp, status varchar, loaded_at timestamp)")
    db.executemany("insert into raw.orders values (?,?,?,?,?)", orders)
    db.execute("create table raw.order_items (order_id int, product_id int, quantity int, unit_price decimal(10,2))")
    db.executemany("insert into raw.order_items values (?,?,?,?)", items)
    # an event log with exact duplicates (at-least-once delivery) and status changes per order
    ev = []
    for (o, c, ts, st, loaded) in orders:
        path = {"placed": ["placed"], "shipped": ["placed", "shipped"], "delivered": ["placed", "shipped", "delivered"], "cancelled": ["placed", "cancelled"]}[st]
        t = ts
        for s in path:
            ev.append((o, s, t))
            if r.random() < 0.05: ev.append((o, s, t))              # duplicate delivery
            t += dt.timedelta(hours=r.randint(2, 40))
    db.execute("create table raw.order_events (order_id int, status varchar, event_ts timestamp)")
    db.executemany("insert into raw.order_events values (?,?,?)", ev)
    return db
