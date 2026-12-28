"""Data + a tiny local orders API for the Python for Data Engineering course."""
import csv, json, os, random, shutil, threading, datetime as dt
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse, parse_qs

HOME = os.path.dirname(os.path.abspath(__file__))
LAND = os.path.join(HOME, "landing")
CITIES = ["Leeds", "Pune", "Berlin", "Austin", "Lyon", "Toronto"]
PRODUCTS = {"P01": ("Keyboard", 49.0), "P02": ("Monitor", 189.0), "P03": ("Mouse", 19.0), "P04": ("Desk lamp", 34.0),
            "P05": ("Chair", 149.0), "P06": ("Headphones", 79.0)}


def make_landing():
    """Writes messy landing files: 3 daily order CSVs and a customers JSON-lines file."""
    r = random.Random(7)
    shutil.rmtree(LAND, ignore_errors=True); os.makedirs(LAND)
    with open(os.path.join(LAND, "customers.jsonl"), "w") as fh:
        for i in range(1, 41):
            rec = {"customer_id": f"C{i:03d}", "name": f"Customer {i}", "city": CITIES[i % 6],
                   "contact": {"email": None if i % 13 == 0 else f"c{i}@mail.com", "phone": f"+1-555-{1000 + i}"}}
            fh.write(json.dumps(rec) + "\n")
    oid = 5000
    for day in (1, 2, 3):
        rows = []
        for _ in range(60):
            oid += 1
            p = r.choice(list(PRODUCTS))
            rows.append({"order_id": oid, "order_date": f"2026-12-0{day}", "customer_id": f"C{r.randint(1, 40):03d}",
                         "product_id": p, "quantity": r.choice([1, 1, 1, 2, 2, 3]), "unit_price": PRODUCTS[p][1]})
        # mess: whitespace, text numbers, a bad date, a negative quantity, a missing customer, exact duplicates
        rows[3]["customer_id"] = "  " + rows[3]["customer_id"] + " "
        rows[7]["quantity"] = -1
        rows[11]["customer_id"] = ""
        rows[15]["order_date"] = "2026-13-0" + str(day)
        rows[19]["unit_price"] = "n/a"
        rows += [dict(rows[22]), dict(rows[23])]
        with open(os.path.join(LAND, f"orders_2026-12-0{day}.csv"), "w", newline="") as fh:
            w = csv.DictWriter(fh, fieldnames=list(rows[0]))
            w.writeheader(); w.writerows(rows)
    return sorted(os.listdir(LAND))


# ---------------- a local API: /api/orders?page=N&page_size=M ----------------
API_ROWS = []
STATE = {"calls": 0, "fail_once": {3}, "rate_once": {5}}


def _api_rows():
    r = random.Random(3)
    rows = []
    for i in range(1, 238):
        p = r.choice(list(PRODUCTS))
        rows.append({"order_id": 9000 + i, "created_at": (dt.datetime(2026, 12, 3, 8) + dt.timedelta(minutes=4 * i)).isoformat(),
                     "customer": {"id": f"C{r.randint(1, 40):03d}", "country": r.choice(["UK", "IN", "DE", "US"])},
                     "items": [{"product_id": p, "qty": r.randint(1, 3)}] + ([{"product_id": "P03", "qty": 1}] if i % 4 == 0 else []),
                     "status": r.choice(["paid", "paid", "paid", "refunded"])})
    return rows


class H(BaseHTTPRequestHandler):
    def log_message(self, *a): pass

    def _send(self, code, body, headers=None):
        b = json.dumps(body).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        for k, v in (headers or {}).items(): self.send_header(k, v)
        self.send_header("Content-Length", str(len(b))); self.end_headers(); self.wfile.write(b)

    def do_GET(self):
        STATE["calls"] += 1
        u = urlparse(self.path); q = parse_qs(u.query)
        if u.path != "/api/orders": return self._send(404, {"error": "not found"})
        if self.headers.get("Authorization") != "Bearer demo-token": return self._send(401, {"error": "missing or wrong token"})
        page = int(q.get("page", ["1"])[0]); size = int(q.get("page_size", ["50"])[0])
        if page in STATE["fail_once"]:
            STATE["fail_once"].discard(page); return self._send(503, {"error": "temporarily unavailable"})
        if page in STATE["rate_once"]:
            STATE["rate_once"].discard(page); return self._send(429, {"error": "too many requests"}, {"Retry-After": "1"})
        chunk = API_ROWS[(page - 1) * size: page * size]
        nxt = page + 1 if page * size < len(API_ROWS) else None
        self._send(200, {"data": chunk, "page": page, "next_page": nxt, "total": len(API_ROWS)})


def start_api():
    global API_ROWS
    API_ROWS = _api_rows()
    STATE.update(calls=0, fail_once={3}, rate_once={5})
    srv = ThreadingHTTPServer(("127.0.0.1", 0), H)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return f"http://127.0.0.1:{srv.server_address[1]}"
