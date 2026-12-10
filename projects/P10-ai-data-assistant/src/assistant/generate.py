"""Sales data for the assistant to answer questions about: Jan 2025 - Nov 2026.

What makes the numbers easy to get wrong (and what the semantic layer encodes):
  * 7% of orders are cancelled and 5% returned: revenue counts completed orders only.
  * Lines carry discounts (0 / 10 / 20%): revenue is net of discount.
  * An order has several lines: "orders" is COUNT(DISTINCT order_id), not COUNT(*).
  * dim_customer holds names and emails: the assistant must never return them.
"""
from __future__ import annotations

import os
from datetime import date, timedelta

import numpy as np
import pandas as pd

CATEGORIES = {"electronics": ["Volt", "Pixel", "Ohm"], "home": ["Nest", "Hearth"], "sports": ["Stride", "Peak"],
              "beauty": ["Glow", "Pure"], "books": ["Folio"], "toys": ["Blocky", "Zoom"]}
REGIONS = {"north": ["Leeds", "York", "Hull"], "south": ["Brighton", "Dover", "Bath"],
           "east": ["Norwich", "Ipswich", "Cambridge"], "west": ["Bristol", "Exeter", "Truro"]}


def generate(out: str, seed: int = 10, n_orders: int = 20000) -> dict:
    rng = np.random.default_rng(seed)
    os.makedirs(out, exist_ok=True)
    prods = []
    for cat, brands in CATEGORIES.items():
        for i in range(10):
            b = brands[i % len(brands)]
            prods.append((f"P{len(prods) + 1:03d}", f"{b} {cat.title()} {i + 1}", cat, b,
                          round(float(rng.uniform(5, 60 if cat != "electronics" else 400)), 2)))
    products = pd.DataFrame(prods, columns=["product_id", "product_name", "category", "brand", "list_price"])
    stores = pd.DataFrame([(f"S{i + 1:02d}", f"{city} store", city, region)
                           for i, (region, city) in enumerate((r, c) for r, cs in REGIONS.items() for c in cs)],
                          columns=["store_id", "store_name", "city", "region"])
    first = ["Ava", "Ben", "Cleo", "Dev", "Ezra", "Faye", "Gus", "Hana", "Ivo", "Jade", "Kian", "Lena"]
    last = ["Shaw", "Patel", "Nowak", "Okafor", "Reyes", "Lund", "Moreau", "Tanaka"]
    customers = pd.DataFrame([(f"C{i:05d}", f"{rng.choice(first)} {rng.choice(last)}", f"user{i}@shop.example",
                               rng.choice(["consumer", "business", "student"], p=[0.7, 0.2, 0.1]),
                               rng.choice(list(REGIONS))) for i in range(1, 801)],
                             columns=["customer_id", "full_name", "email", "segment", "home_region"])

    start, days = date(2025, 1, 1), (date(2026, 11, 30) - date(2025, 1, 1)).days + 1
    growth = np.linspace(1.0, 1.4, days) * (1 + 0.35 * np.isin([(start + timedelta(int(d))).month for d in range(days)], [11, 12]))
    order_days = rng.choice(days, n_orders, p=growth / growth.sum())
    lines = []
    for k, d in enumerate(sorted(order_days)):
        oid = f"O{k + 1:06d}"
        cust = customers.customer_id.iloc[int(rng.integers(0, len(customers)))]
        channel = rng.choice(["online", "store"], p=[0.55, 0.45])
        store = stores.store_id.iloc[int(rng.integers(0, len(stores)))]
        status = rng.choice(["completed", "cancelled", "returned"], p=[0.88, 0.07, 0.05])
        disc = float(rng.choice([0.0, 0.1, 0.2], p=[0.7, 0.2, 0.1]))
        for ln in range(int(rng.integers(1, 5))):
            p = products.iloc[int(rng.integers(0, len(products)))]
            lines.append((oid, ln + 1, start + timedelta(int(d)), cust, p.product_id, store, channel,
                          int(rng.integers(1, 4)), p.list_price, disc, status))
    fact = pd.DataFrame(lines, columns=["order_id", "line_no", "order_date", "customer_id", "product_id", "store_id",
                                        "channel", "quantity", "unit_price", "discount", "status"])
    products.to_csv(f"{out}/dim_product.csv", index=False)
    stores.to_csv(f"{out}/dim_store.csv", index=False)
    customers.to_csv(f"{out}/dim_customer.csv", index=False)
    fact.to_csv(f"{out}/fact_order_lines.csv", index=False)
    return {"orders": n_orders, "lines": len(fact), "products": len(products), "stores": len(stores),
            "customers": len(customers), "status": fact.drop_duplicates("order_id").status.value_counts().to_dict()}


def load(lake, landing: str) -> dict:
    """Typed Delta tables from the CSVs."""
    from pyspark.sql import functions as F
    r = lake.spark.read.option("header", True).option("inferSchema", True)
    lake.write(r.csv(f"{landing}/dim_product.csv").withColumn("list_price", F.col("list_price").cast("decimal(10,2)")), "dim_product")
    lake.write(r.csv(f"{landing}/dim_store.csv"), "dim_store")
    lake.write(r.csv(f"{landing}/dim_customer.csv"), "dim_customer")
    f = (r.csv(f"{landing}/fact_order_lines.csv")
         .withColumn("order_date", F.to_date("order_date"))
         .withColumn("unit_price", F.col("unit_price").cast("decimal(10,2)"))
         .withColumn("discount", F.col("discount").cast("decimal(3,2)")))
    lake.write(f, "fact_order_lines")
    return {t: lake.read(t).count() for t in ("fact_order_lines", "dim_product", "dim_store", "dim_customer")}


if __name__ == "__main__":
    import sys
    print(generate(sys.argv[1] if len(sys.argv) > 1 else "landing"))
