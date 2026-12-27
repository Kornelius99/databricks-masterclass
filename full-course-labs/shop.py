"""ShopFlow loader for the labs: reads the CSVs with explicit schemas and registers temp views."""
import os
SCHEMAS = {
    "customers":   "customer_id int, first_name string, last_name string, email string, country string, signup_date date, segment string",
    "products":    "product_id int, product_name string, category string, unit_price double, unit_cost double",
    "orders":      "order_id int, customer_id int, order_ts timestamp, status string, channel string",
    "order_items": "order_id int, line_no int, product_id int, quantity int, discount_pct double",
    "web_events":  "event_id int, customer_id int, event_ts timestamp, event_type string",
}
DEFAULT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "datasets", "shopflow", "csv")
def load(spark, data=DEFAULT):
    out = {}
    for name, schema in SCHEMAS.items():
        df = spark.read.option("header", True).option("escape", "\"").schema(schema).csv(f"{data}/{name}.csv")
        df.createOrReplaceTempView(name); out[name] = df
    return out
