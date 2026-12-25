"""A local stand-in for RideFlow's payments REST API (real HTTP on localhost), for Module 6.
POST /oauth/token            client_credentials -> bearer token (valid for 12 requests, to show expiry)
GET  /v1/payments?page=N     paginated JSON with a 'next' link; needs Bearer token
Built-in, deterministic misbehaviour (like real APIs): page 3 -> 429 once (Retry-After: 1); page 6 -> 500 once.
"""
import json, threading, secrets
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse, parse_qs
import rideflow

CLIENT_ID, CLIENT_SECRET = "rideflow-ingest", "local-demo-secret"   # local demo only, not a real secret
PAGE_SIZE = 1000

class State:
    def __init__(self):
        self.rows = rideflow.payments(); self.tokens = {}; self.hits = {}; self.log = []

def make_handler(st):
    class H(BaseHTTPRequestHandler):
        def log_message(self, *a): pass
        def _send(self, code, body, headers=None):
            b = json.dumps(body).encode(); self.send_response(code)
            self.send_header("Content-Type", "application/json"); self.send_header("Content-Length", str(len(b)))
            for k, v in (headers or {}).items(): self.send_header(k, v)
            self.end_headers(); self.wfile.write(b)
        def do_POST(self):
            n = int(self.headers.get("Content-Length", 0)); form = parse_qs(self.rfile.read(n).decode())
            if urlparse(self.path).path != "/oauth/token": return self._send(404, {"error": "not_found"})
            if form.get("client_id", [""])[0] != CLIENT_ID or form.get("client_secret", [""])[0] != CLIENT_SECRET:
                st.log.append("POST /oauth/token 401"); return self._send(401, {"error": "invalid_client"})
            tok = secrets.token_hex(8); st.tokens[tok] = 12; st.log.append("POST /oauth/token 200")
            self._send(200, {"access_token": tok, "token_type": "Bearer", "expires_in": 3600})
        def do_GET(self):
            u = urlparse(self.path); q = parse_qs(u.query)
            if u.path != "/v1/payments": return self._send(404, {"error": "not_found"})
            tok = self.headers.get("Authorization", "").replace("Bearer ", "")
            if st.tokens.get(tok, 0) <= 0:
                st.log.append(f"GET page={q.get('page', ['1'])[0]} 401"); return self._send(401, {"error": "invalid_token"})
            st.tokens[tok] -= 1
            page = int(q.get("page", ["1"])[0]); key = page; st.hits[key] = st.hits.get(key, 0) + 1
            if page == 3 and st.hits[key] == 1:
                st.log.append(f"GET page={page} 429"); return self._send(429, {"error": "rate_limited"}, {"Retry-After": "1"})
            if page == 6 and st.hits[key] == 1:
                st.log.append(f"GET page={page} 500"); return self._send(500, {"error": "internal"})
            since = q.get("updated_since", [None])[0]
            rows = [r for r in st.rows if not since or r["event_time"] > since]
            chunk = rows[(page - 1) * PAGE_SIZE: page * PAGE_SIZE]
            nxt = f"/v1/payments?page={page + 1}" + (f"&updated_since={since}" if since else "") if page * PAGE_SIZE < len(rows) else None
            st.log.append(f"GET page={page} 200")
            self._send(200, {"data": chunk, "page": page, "total": len(rows), "next": nxt})
    return H

def start(port=18080):
    st = State()
    srv = ThreadingHTTPServer(("127.0.0.1", port), make_handler(st))
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv, st
