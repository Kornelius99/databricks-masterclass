"""Local Azure helpers for the course. Azurite = Microsoft's official local Azure Storage emulator."""
import os, subprocess, time, socket
PORT = int(os.environ.get("AZURITE_PORT", "10000"))
AZ_DIR = "/var/tmp/azurite" + ("" if PORT == 10000 else str(PORT))
CONN = ("DefaultEndpointsProtocol=http;AccountName=devstoreaccount1;"
        "AccountKey=Eby8vdM02xNOcqFlqUwJPLlmEtlCDXJ1OUzFT50uSRZ6IFsuFq2UVErCz4I6tq/K1SZFPTOtr/KBHBeksoGMGw==;"
        "BlobEndpoint=http://127.0.0.1:%d/devstoreaccount1;" % PORT)

def start_azurite():
    s = socket.socket()
    try:
        s.connect(("127.0.0.1", PORT)); s.close(); return "already running"
    except OSError:
        pass
    os.makedirs(AZ_DIR, exist_ok=True)
    subprocess.Popen(["azurite-blob", "--silent", "--location", AZ_DIR, "--blobHost", "127.0.0.1", "--blobPort", str(PORT),
                      "--skipApiVersionCheck", "--disableTelemetry"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    for _ in range(50):
        try:
            socket.create_connection(("127.0.0.1", PORT), 0.2).close(); return "started"
        except OSError:
            time.sleep(0.2)
    raise RuntimeError("azurite did not start")

def blob_service():
    from azure.storage.blob import BlobServiceClient
    return BlobServiceClient.from_connection_string(CONN)

def reset_storage():
    svc = blob_service()
    for c in svc.list_containers():
        svc.delete_container(c.name)
    return svc
