"""Real local stand-ins for the source systems in the Data Factory deep dive. Everything here really runs:
- PostgreSQL 16 (a real database server)            start_postgres()
- an SFTP server (paramiko, real SSH/SFTP protocol)  start_sftp()
- an S3-compatible API (moto, real S3 REST calls)    start_s3()
Ports are offset from AZURITE_PORT so parallel renders don't collide. Passwords here are local demo values only."""
import os, socket, subprocess, threading, time, shutil

PORT = int(os.environ.get("AZURITE_PORT", "10000")); OFF = PORT - 10000
PG_BIN = "/usr/lib/postgresql/16/bin"
PG_PASSWORD = "local-demo-only"   # local throwaway server, not a real secret

def _wait(port, t=20):
    for _ in range(t * 10):
        try: socket.create_connection(("127.0.0.1", port), 0.2).close(); return True
        except OSError: time.sleep(0.1)
    raise RuntimeError(f"port {port} never opened")

# ---------------- PostgreSQL ----------------
def start_postgres():
    port = 15400 + OFF; d = f"/var/tmp/pg{port}"
    subprocess.run(f"pkill -f 'postgres -D {d}'", shell=True); time.sleep(0.5)
    shutil.rmtree(d, ignore_errors=True)
    run = lambda *a: subprocess.run(list(a), check=True, capture_output=True, user="postgres" if os.geteuid() == 0 else None)
    os.makedirs(d); shutil.chown(d, "postgres") if os.geteuid() == 0 else None
    pw = f"{d}.pw"; open(pw, "w").write(PG_PASSWORD); shutil.chown(pw, "postgres") if os.geteuid() == 0 else None
    run(f"{PG_BIN}/initdb", "-D", d, "-U", "postgres", "--auth=scram-sha-256", "--pwfile", pw, "-E", "UTF8")
    subprocess.Popen([f"{PG_BIN}/postgres", "-D", d, "-p", str(port), "-k", "/tmp", "-c", "listen_addresses=127.0.0.1", "-c", "wal_level=logical", "-c", "max_wal_senders=4", "-c", "max_replication_slots=4"],
                     stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, user="postgres" if os.geteuid() == 0 else None)
    _wait(port); time.sleep(0.5)
    return f"postgresql://postgres:{PG_PASSWORD}@127.0.0.1:{port}/postgres"

# ---------------- SFTP ----------------
def start_sftp(root, user="partner", password="local-demo-only"):
    import paramiko
    port = 12200 + OFF; os.makedirs(root, exist_ok=True); key = paramiko.RSAKey.generate(2048)

    class Server(paramiko.ServerInterface):
        def check_auth_password(self, u, p): return paramiko.AUTH_SUCCESSFUL if (u, p) == (user, password) else paramiko.AUTH_FAILED
        def get_allowed_auths(self, u): return "password"
        def check_channel_request(self, kind, cid): return paramiko.OPEN_SUCCEEDED

    class Handle(paramiko.SFTPHandle):
        def stat(self): return paramiko.SFTPAttributes.from_stat(os.fstat(self.readfile.fileno()))

    class SFTP(paramiko.SFTPServerInterface):
        def _p(self, p): return os.path.join(root, p.lstrip("/"))
        def list_folder(self, p):
            out = []
            for n in sorted(os.listdir(self._p(p))):
                a = paramiko.SFTPAttributes.from_stat(os.stat(os.path.join(self._p(p), n))); a.filename = n; out.append(a)
            return out
        def stat(self, p):
            try: return paramiko.SFTPAttributes.from_stat(os.stat(self._p(p)))
            except OSError as e: return paramiko.SFTPServer.convert_errno(e.errno)
        lstat = stat
        def open(self, p, flags, attr):
            try:
                mode = "rb" if not flags & (os.O_WRONLY | os.O_RDWR) else "wb"
                f = open(self._p(p), mode); h = Handle(flags); h.filename = self._p(p)
                if mode == "rb": h.readfile = f
                else: h.writefile = f; h.readfile = f
                return h
            except OSError as e: return paramiko.SFTPServer.convert_errno(e.errno)
        def remove(self, p): os.remove(self._p(p)); return paramiko.SFTP_OK
        def rename(self, a, b): os.rename(self._p(a), self._p(b)); return paramiko.SFTP_OK
        def mkdir(self, p, attr): os.makedirs(self._p(p), exist_ok=True); return paramiko.SFTP_OK

    sock = socket.socket(); sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    sock.bind(("127.0.0.1", port)); sock.listen(20)

    def serve():
        while True:
            c, _ = sock.accept(); t = paramiko.Transport(c); t.add_server_key(key)
            t.set_subsystem_handler("sftp", paramiko.SFTPServer, SFTP); t.start_server(server=Server())
    threading.Thread(target=serve, daemon=True).start()
    return port

def sftp_client(port, user="partner", password="local-demo-only"):
    import paramiko
    t = paramiko.Transport(("127.0.0.1", port)); t.connect(username=user, password=password)
    return paramiko.SFTPClient.from_transport(t)

# ---------------- S3 (moto) ----------------
def start_s3():
    import logging; logging.getLogger("werkzeug").setLevel(logging.ERROR)
    from moto.server import ThreadedMotoServer
    port = 15000 + OFF; s = ThreadedMotoServer(ip_address="127.0.0.1", port=port, verbose=False); s.start(); _wait(port)
    import boto3
    return boto3.client("s3", endpoint_url=f"http://127.0.0.1:{port}", region_name="eu-west-2",
                        aws_access_key_id="local", aws_secret_access_key="local")
