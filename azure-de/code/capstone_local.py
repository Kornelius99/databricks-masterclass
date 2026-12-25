"""Module 12: glue for the end-to-end run. Landing lives in Azurite (ADF writes there); Spark reads a local
mirror of it (on Azure, Spark reads abfss:// directly; locally there's no ABFS endpoint, so we sync)."""
import os

def sync_landing(container, local_root):
    """Mirror new blobs from the Azurite 'landing' container to a local folder. Returns how many files were new."""
    n = 0
    for b in container.list_blobs():
        p = os.path.join(local_root, b.name)
        if os.path.exists(p) and os.path.getsize(p) == b.size: continue
        os.makedirs(os.path.dirname(p), exist_ok=True)
        open(p, "wb").write(container.download_blob(b.name).readall()); n += 1
    return n
