# Python for Data Engineering · Module 3: calling APIs: auth, pagination, retries, 429 rate limits, flattening
# The code from the video, in the order it is shown.

# ---- One request
import requests
r = requests.get(f"{BASE}/api/orders", params={"page": 1, "page_size": 50}, timeout=10)
print(r.status_code, r.json())

# ---- Pagination: follow next_page
def fetch_all_naive():
    page, out = 1, []
    while page:
        r = s.get(f"{BASE}/api/orders", params={"page": page, "page_size": 50}, timeout=10)
        r.raise_for_status()
        out += r.json()["data"]; page = r.json()["next_page"]
    return out
fetch_all_naive()

# ---- Retries with backoff
def get_with_retry(url, params, tries=4):
    for attempt in range(1, tries + 1):
        r = s.get(url, params=params, timeout=10)
        if r.status_code in (429, 500, 502, 503, 504) and attempt < tries:
            wait = float(r.headers.get("Retry-After", 0.2 * 2 ** attempt))
            print(f"  page {params['page']}: {r.status_code}, retry {attempt} in {wait:g}s")
            time.sleep(wait); continue
        r.raise_for_status(); return r.json()

def fetch_all():
    page, out = 1, []
    while page:
        body = get_with_retry(f"{BASE}/api/orders", {"page": page, "page_size": 50})
        out += body["data"]; page = body["next_page"]
    return out
orders = fetch_all()
print(len(orders), "orders fetched")

# ---- Flatten: one row per order line
lines = [{"order_id": o["order_id"], "created_at": o["created_at"], "customer_id": o["customer"]["id"],
          "country": o["customer"]["country"], "status": o["status"], **item}
         for o in orders for item in o["items"]]
print(len(orders), "orders ->", len(lines), "order lines")
lines[:2]

