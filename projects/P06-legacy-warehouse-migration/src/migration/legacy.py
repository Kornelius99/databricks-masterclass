"""A small 'legacy warehouse' in SQLite, standing in for the SQL Server / Oracle / Teradata box you are migrating off.

It has the habits real legacy warehouses have:
  * CHAR keys padded with spaces:            customer_id = 'C000123   '
  * dates as text in a local format:         order_date  = '07/03/2026' (day first)
  * money as integer cents:                  unit_price_cents = 1999
  * status codes nobody remembers:           'C' complete, 'X' cancelled, 'P' pending
  * empty string meaning "unknown":          email = ''
  * NULL meaning zero:                       discount_pct = NULL
  * a hard-coded report view the business trusts: vw_monthly_revenue
  * hard deletes ("purge jobs") that leave no trace

`apply_day2_changes()` simulates the legacy system carrying on during the parallel run.
"""
from __future__ import annotations

import os
import random
import sqlite3
from datetime import datetime, timedelta

DDL = """
CREATE TABLE dbo_customers (customer_id CHAR(10) PRIMARY KEY, full_name VARCHAR(80), email VARCHAR(120), country CHAR(2),
                            created_at TEXT, last_modified TEXT);
CREATE TABLE dbo_products  (product_id INTEGER PRIMARY KEY, product_name VARCHAR(80), category VARCHAR(30), list_price REAL);
CREATE TABLE dbo_orders    (order_id INTEGER PRIMARY KEY, customer_id CHAR(10), order_date TEXT, status CHAR(1), channel VARCHAR(10),
                            last_modified TEXT);
CREATE TABLE dbo_order_lines (order_id INTEGER, line_no INTEGER, product_id INTEGER, qty INTEGER, unit_price_cents INTEGER,
                              discount_pct REAL, PRIMARY KEY (order_id, line_no));
CREATE VIEW vw_monthly_revenue AS
  SELECT substr(o.order_date, 7, 4) || '-' || substr(o.order_date, 4, 2) AS month,
         c.country,
         COUNT(DISTINCT o.order_id) AS orders,
         ROUND(SUM(l.qty * l.unit_price_cents * (100 - IFNULL(l.discount_pct, 0)) / 100.0) / 100.0, 2) AS revenue
  FROM dbo_orders o
  JOIN dbo_order_lines l ON l.order_id = o.order_id
  JOIN dbo_customers c ON c.customer_id = o.customer_id
  WHERE o.status = 'C'
  GROUP BY 1, 2;
"""
COUNTRIES = ["AE", "SA", "GB", "IN", "US", "DE"]
CATEGORIES = ["Electronics", "Home", "Fashion", "Beauty", "Sports"]


def _ts(t: datetime) -> str:
    return t.strftime("%Y-%m-%d %H:%M:%S")


def build_legacy(db_path: str, customers: int = 500, products: int = 50, orders: int = 5000, seed: int = 21) -> dict:
    if os.path.exists(db_path):
        os.remove(db_path)
    rnd = random.Random(seed)
    con = sqlite3.connect(db_path)
    con.executescript(DDL)
    t0 = datetime(2026, 9, 30, 23, 0, 0)
    cust = []
    for i in range(1, customers + 1):
        email = "" if rnd.random() < 0.05 else f"customer{i}@example.com"
        cust.append((f"C{i:06d}".ljust(10), f"Customer {i}", email, rnd.choice(COUNTRIES),
                     _ts(datetime(2024, 1, 1) + timedelta(days=rnd.randint(0, 600))), _ts(t0)))
    con.executemany("INSERT INTO dbo_customers VALUES (?,?,?,?,?,?)", cust)
    con.executemany("INSERT INTO dbo_products VALUES (?,?,?,?)",
                    [(p, f"Product {p}", rnd.choice(CATEGORIES), round(rnd.uniform(5, 400), 2)) for p in range(1, products + 1)])
    prices = dict(con.execute("SELECT product_id, list_price FROM dbo_products").fetchall())
    oid = 0
    for _ in range(orders):
        oid += 1
        _insert_order(con, rnd, oid, rnd.randint(1, customers), datetime(2026, 7, 1) + timedelta(minutes=rnd.randint(0, 92 * 1440)),
                      prices, t0)
    con.commit()
    con.close()
    return {"customers": customers, "products": products, "orders": orders}


def _insert_order(con, rnd, oid, cust_no, when, prices, modified):
    status = rnd.choices(["C", "X", "P"], [0.85, 0.08, 0.07])[0]
    con.execute("INSERT INTO dbo_orders VALUES (?,?,?,?,?,?)",
                (oid, f"C{cust_no:06d}".ljust(10), when.strftime("%d/%m/%Y"), status, rnd.choice(["web", "store", "app"]),
                 _ts(modified)))
    for line in range(1, rnd.randint(1, 5) + 1):
        pid = rnd.randint(1, len(prices))
        disc = None if rnd.random() < 0.6 else rnd.choice([5.0, 10.0, 15.0])
        con.execute("INSERT INTO dbo_order_lines VALUES (?,?,?,?,?,?)",
                    (oid, line, pid, rnd.randint(1, 4), int(round(prices[pid] * 100)), disc))


def apply_day2_changes(db_path: str, seed: int = 22) -> dict:
    """The legacy system keeps running during the parallel run: updates, new orders, cancellations and a purge."""
    rnd = random.Random(seed)
    con = sqlite3.connect(db_path)
    t1 = datetime(2026, 10, 1, 22, 0, 0)
    ids = [r[0] for r in con.execute("SELECT customer_id FROM dbo_customers").fetchall()]
    upd = rnd.sample(ids, 120)
    for c in upd:
        con.execute("UPDATE dbo_customers SET country = ?, email = ?, last_modified = ? WHERE customer_id = ?",
                    (rnd.choice(COUNTRIES), f"new.{c.strip().lower()}@example.com", _ts(t1), c))
    prices = dict(con.execute("SELECT product_id, list_price FROM dbo_products").fetchall())
    max_oid = con.execute("SELECT MAX(order_id) FROM dbo_orders").fetchone()[0]
    for k in range(1, 301):
        _insert_order(con, rnd, max_oid + k, rnd.randint(1, len(ids)), datetime(2026, 10, 1) + timedelta(minutes=rnd.randint(0, 1300)),
                      prices, t1)
    open_orders = [r[0] for r in con.execute("SELECT order_id FROM dbo_orders WHERE status = 'P' AND order_id <= ?", (max_oid,))]
    cancelled = rnd.sample(open_orders, 40)
    con.executemany("UPDATE dbo_orders SET status = 'X', last_modified = ? WHERE order_id = ?", [(_ts(t1), o) for o in cancelled])
    # an order whose lines were edited: one line removed, so the line MERGE must delete it too
    edited = rnd.choice([r[0] for r in con.execute(
        "SELECT order_id FROM dbo_order_lines WHERE order_id <= ? GROUP BY order_id HAVING COUNT(*) >= 3", (max_oid,))])
    con.execute("DELETE FROM dbo_order_lines WHERE order_id = ? AND line_no = (SELECT MAX(line_no) FROM dbo_order_lines WHERE order_id = ?)",
                (edited, edited))
    con.execute("UPDATE dbo_orders SET last_modified = ? WHERE order_id = ?", (_ts(t1), edited))
    purged = rnd.sample([o for o in range(1, 1000) if o not in cancelled and o != edited], 15)   # hard delete, no trace
    con.executemany("DELETE FROM dbo_order_lines WHERE order_id = ?", [(o,) for o in purged])
    con.executemany("DELETE FROM dbo_orders WHERE order_id = ?", [(o,) for o in purged])
    con.commit()
    con.close()
    return {"customers_updated": len(upd), "orders_inserted": 300, "orders_cancelled": len(cancelled),
            "orders_purged": sorted(purged), "order_edited": edited}
