"""D3 helpers: what ADF's file-based copy options do, implemented against real SFTP / S3 / Azurite.
- wildcard folder + file name          (wildcardFileName)
- last-modified window                 (modifiedDatetimeStart / modifiedDatetimeEnd)
- move / delete after copy             (deleteFilesAfterCompletion, or a copy + delete)
- a processed-files ledger             (the control-table alternative to time windows)"""
import fnmatch, hashlib, base64
from datetime import datetime, timezone

def sftp_list(sftp, folder, pattern="*", since=None, until=None):
    out = []
    for a in sftp.listdir_attr(folder):
        if not fnmatch.fnmatch(a.filename, pattern): continue
        mt = datetime.fromtimestamp(a.st_mtime, timezone.utc)
        if since and mt < since: continue
        if until and mt >= until: continue
        out.append((a.filename, a.st_size, mt))
    return sorted(out)

def sftp_to_blob(sftp, folder, files, container, prefix, move_to=None):
    done = []
    for name, size, mt in files:
        with sftp.open(f"{folder}/{name}") as f: data = f.read()
        container.upload_blob(f"{prefix}/{name}", data, overwrite=True)
        if move_to: sftp.rename(f"{folder}/{name}", f"{move_to}/{name}")
        done.append((name, len(data)))
    return done

def s3_to_blob(s3, bucket, prefix, container, sink_prefix):
    """Binary copy, preserving the folder structure, verifying MD5 of every object after the copy."""
    out = []
    for o in s3.list_objects_v2(Bucket=bucket, Prefix=prefix).get("Contents", []):
        body = s3.get_object(Bucket=bucket, Key=o["Key"])["Body"].read()
        dest = sink_prefix + "/" + o["Key"][len(prefix):].lstrip("/")
        container.upload_blob(dest, body, overwrite=True)
        props = container.get_blob_client(dest).get_blob_properties()
        src_md5 = o["ETag"].strip('"')
        dst_md5 = bytes(props.content_settings.content_md5).hex() if props.content_settings.content_md5 else None
        out.append((o["Key"], dest, len(body), src_md5 == dst_md5))
    return out
