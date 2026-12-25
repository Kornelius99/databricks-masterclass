"""Layer-by-layer connection check: DNS -> TCP -> (TLS) -> HTTP/auth. What you run FROM the integration runtime machine."""
import socket, time
def diagnose(host, port, http_path=None, timeout=3):
    out = []
    try:
        ip = socket.gethostbyname(host); out.append(f"DNS  ok    {host} -> {ip}")
    except socket.gaierror as e:
        out.append(f"DNS  FAIL  {host}: name not found"); return out
    t = time.perf_counter()
    try:
        s = socket.create_connection((ip, port), timeout=timeout); s.close()
        out.append(f"TCP  ok    {ip}:{port} in {(time.perf_counter()-t)*1000:.0f} ms")
    except ConnectionRefusedError:
        out.append(f"TCP  FAIL  {ip}:{port} refused -> host reachable, nothing listening (service down / wrong port)"); return out
    except (socket.timeout, TimeoutError):
        out.append(f"TCP  FAIL  {ip}:{port} timed out after {timeout}s -> packets dropped (firewall / NSG / routing)"); return out
    except OSError as e:
        out.append(f"TCP  FAIL  {ip}:{port} {e.strerror} -> no route (VPN / VNet peering / UDR)"); return out
    if http_path:
        import requests
        s = requests.Session(); s.trust_env = False
        try:
            r = s.get(f"http://{host}:{port}{http_path}", timeout=timeout)
        except requests.exceptions.ReadTimeout:
            out.append(f"HTTP FAIL  connected, but no response in {timeout}s -> app hung / proxy / TLS inspection"); return out
        out.append(f"HTTP {'ok  ' if r.ok else 'FAIL'}  GET {http_path} -> {r.status_code} {r.reason}")
    return out

def hanging_server(port):
    """Accepts TCP connections and never answers: what a hung app or a misbehaving proxy looks like."""
    import threading
    srv = socket.socket(); srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1); srv.bind(("127.0.0.1", port)); srv.listen(5)
    keep = []
    def loop():
        while True:
            c, _ = srv.accept(); keep.append(c)
    threading.Thread(target=loop, daemon=True).start(); return srv
