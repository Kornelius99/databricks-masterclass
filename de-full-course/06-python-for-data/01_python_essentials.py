# Python for Data (pandas) · Module 1: Python essentials for data work
# The code from the video, in the order it is shown.

# ---- Values, types and f-strings
order_id = 1042            # int
unit_price = 49.99         # float
channel = "web"            # str
is_completed = True        # bool
discount = None            # "no value", like SQL NULL

total = 3 * unit_price
print(type(order_id), type(unit_price), type(discount))
print(f"Order {order_id} via {channel}: {total:,.2f}")

# ---- Strings: the cleaning toolkit
raw = "  AVA.PATEL@Example.com "

email = raw.strip().lower()
user, domain = email.split("@")

print(repr(raw))
print(email)
print(user, "|", domain)
print(email.endswith(".com"), "@" in email)
print("ava patel".title(), "-".join(["2024", "03", "05"]))

# ---- Lists: ordered collections
prices = [49.99, 15.00, 120.00, 8.50]

prices.append(32.00)
print(prices[0], prices[-1])      # first, last
print(prices[1:3])                # slice: index 1 and 2
print(len(prices), sum(prices), max(prices))
print(sorted(prices, reverse=True)[:3])

# ---- Dicts: the shape of a record (and of JSON)
customer = {"id": 2, "name": "Ava Patel", "country": "India"}

customer["segment"] = "consumer"        # add / update
print(customer["name"])
print(customer.get("email"))            # missing key -> None
print(customer.get("email", "unknown")) # with a default
for key, value in customer.items():
    print(f"  {key:8} = {value}")

# ---- Loops and conditions
orders = [
    {"id": 1, "status": "completed", "value": 120.0},
    {"id": 2, "status": "cancelled", "value": 45.0},
    {"id": 3, "status": "completed", "value": 80.0},
]
revenue = 0
for o in orders:
    if o["status"] != "completed":
        continue                      # skip this one
    revenue += o["value"]
print("Completed revenue:", revenue)

# ---- Comprehensions: loops in one line
completed = [o for o in orders if o["status"] == "completed"]
values = [o["value"] for o in completed]
by_id = {o["id"]: o["status"] for o in orders}
channels = {"web", "app", "web", "store"}   # a set: unique values

print(values)
print(by_id)
print(sorted(channels))

# ---- Functions: name your logic, then reuse it
def order_value(qty, price, discount_pct=0.0):
    """Value of one order line after discount."""
    if not 0 <= discount_pct < 1:
        raise ValueError(f"bad discount: {discount_pct}")
    return round(qty * price * (1 - discount_pct), 2)

print(order_value(3, 49.99))
print(order_value(qty=2, price=120, discount_pct=0.15))
order_value(1, 10, discount_pct=15)

