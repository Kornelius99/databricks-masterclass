"""Local stand-ins for SaaS APIs (real HTTP on localhost), for Data Factory deep dive 5. Labelled on screen as stand-ins.
CRM-style query API (behaves like a Salesforce REST query):
  GET /query?since=ISO&deleted=0|1  -> {"totalSize", "done", "records", "nextRecordsUrl"}  (2000 records per page)
  'query' never returns deleted records; 'queryAll' (deleted=1) also returns IsDeleted=true rows.
  Every request counts against a daily API allowance (X-Api-Usage header: used/limit).
Link-header API (RFC 5988, like GitHub/ServiceNow-style list endpoints): GET /items?page=N -> Link: <...>; rel="next"
"""
import json, threading
from datetime import datetime, timedelta
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse, parse_qs

PAGE, LIMIT = 2000, 15000

def accounts():
    base = datetime(2026, 12, 1)
    rows = [{"Id": f"001{i:07d}", "Name": f"Fleet partner {i}", "City": ["London", "Leeds", "Bristol"][i % 3],
             "SystemModstamp": (base + timedelta(minutes=4 * i)).isoformat(), "IsDeleted": False} for i in range(1, 9001)]
    return rows

class State:
    def __init__(self): self.rows = accounts(); self.used = 0
    def touch(self, ids, when):
        for r in self.rows:
            if r["Id"] in ids: r["SystemModstamp"] = when
    def delete(self, ids, when):
        for r in self.rows:
            if r["Id"] in ids: r["IsDeleted"] = True; r["SystemModstamp"] = when

def make_handler(st):
    class H(BaseHTTPRequestHandler):
        def log_message(self, *a): pass
        def _send(self, code, body, headers=None):
            b = json.dumps(body).encode(); self.send_response(code)
            self.send_header("Content-Type", "application/json"); self.send_header("Content-Length", str(len(b)))
            for k, v in (headers or {}).items(): self.send_header(k, v)
            self.end_headers(); self.wfile.write(b)
        def do_GET(self):
            u = urlparse(self.path); q = {k: v[0] for k, v in parse_qs(u.query).items()}
            st.used += 1
            usage = {"X-Api-Usage": f"{st.used}/{LIMIT}"}
            if st.used > LIMIT: return self._send(403, [{"errorCode": "REQUEST_LIMIT_EXCEEDED"}], usage)
            if u.path == "/query":
                since, all_ = q.get("since"), q.get("deleted") == "1"
                rows = sorted((r for r in st.rows if (all_ or not r["IsDeleted"]) and (not since or r["SystemModstamp"] > since)),
                              key=lambda r: (r["SystemModstamp"], r["Id"]))
                start = int(q.get("offset", 0)); chunk = rows[start:start + PAGE]
                done = start + PAGE >= len(rows)
                nxt = None if done else f"/query?offset={start + PAGE}" + (f"&since={since}" if since else "") + ("&deleted=1" if all_ else "")
                return self._send(200, {"totalSize": len(rows), "done": done, "records": chunk, "nextRecordsUrl": nxt}, usage)
            if u.path == "/items":
                page = int(q.get("page", 1)); items = list(range(1, 251)); size = 100
                chunk = items[(page - 1) * size: page * size]
                link = {"Link": f'<http://{self.headers["Host"]}/items?page={page + 1}>; rel="next"'} if page * size < len(items) else {}
                return self._send(200, chunk, {**usage, **link})
            self._send(404, {"error": "not_found"})
    return H

def start(port):
    st = State(); srv = ThreadingHTTPServer(("127.0.0.1", port), make_handler(st))
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv, st
