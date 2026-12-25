"""Deep-dive helpers: ADF-style linked services that really connect.
- VAULT: a local stand-in for Azure Key Vault (name -> value). Linked services reference secrets by name, as in ADF.
- resolve(): replaces {"type": "AzureKeyVaultSecret", "secretName": ...} with the vault value (fails like ADF if missing).
- test_connection(): what the 'Test connection' button does, for real, against the local servers.
- plan_runtime(): which integration runtime + auth a source needs (the decision table from the video)."""
import json, socket

VAULT = {}

def kv(name): return {"type": "AzureKeyVaultSecret", "secretName": name,
                      "store": {"referenceName": "ls_keyvault", "type": "LinkedServiceReference"}}

def resolve(v):
    if isinstance(v, dict) and v.get("type") == "AzureKeyVaultSecret":
        if v["secretName"] not in VAULT:
            raise KeyError(f"Key Vault: secret '{v['secretName']}' not found, or no get permission")
        return VAULT[v["secretName"]]
    if isinstance(v, dict): return {k: resolve(x) for k, x in v.items()}
    return v

def _short(e):
    s = str(e).strip().splitlines()[0] if str(e).strip() else type(e).__name__
    if "FATAL:" in s: s = "FATAL:" + s.split("FATAL:", 1)[1]
    if "failed:" in s and "FATAL" not in s: s = s.split("failed:", 1)[1].strip()
    return f"{type(e).__name__}: {s[:110]}"

def test_connection(ls):
    t = ls["properties"]["type"]
    try:
        p = resolve(ls["properties"]["typeProperties"])
        if t == "PostgreSql":
            import psycopg
            with psycopg.connect(host=p["server"], port=p["port"], dbname=p["database"], user=p["username"],
                                 password=p["password"], connect_timeout=3) as c:
                return "OK  " + c.execute("SELECT 'PostgreSQL ' || current_setting('server_version')").fetchone()[0]
        if t == "Sftp":
            import paramiko
            tr = paramiko.Transport((p["host"], p["port"])); tr.banner_timeout = 3
            tr.connect(username=p["userName"], password=p["password"])
            n = len(paramiko.SFTPClient.from_transport(tr).listdir(p.get("folder", "/"))); tr.close()
            return f"OK  SFTP, {n} entries in {p.get('folder', '/')}"
        if t == "AmazonS3":
            import boto3
            s3 = boto3.client("s3", endpoint_url=p["serviceUrl"], aws_access_key_id=p["accessKeyId"],
                              aws_secret_access_key=p["secretAccessKey"], region_name="eu-west-2")
            n = s3.list_objects_v2(Bucket=p["bucket"]).get("KeyCount", 0)
            return f"OK  S3 bucket '{p['bucket']}', {n} objects"
        if t == "RestService":
            import requests
            h = requests.Session(); h.trust_env = False
            r = h.post(p["tokenEndpoint"], data={"grant_type": "client_credentials", "client_id": p["clientId"],
                                                 "client_secret": p["clientSecret"]}, timeout=3)
            if r.status_code != 200: return f"FAIL token endpoint -> HTTP {r.status_code} {r.text[:60]}"
            r = h.get(p["url"] + "?page=1", headers={"Authorization": "Bearer " + r.json()["access_token"]}, timeout=3)
            return f"OK  REST, HTTP {r.status_code}" if r.ok else f"FAIL HTTP {r.status_code} {r.text[:60]}"
        if t == "AzureBlobStorage":
            from azure.storage.blob import BlobServiceClient
            svc = BlobServiceClient.from_connection_string(p["connectionString"])
            return "OK  storage, containers: " + ", ".join(c.name for c in svc.list_containers(timeout=3))
        return f"SKIP no local server for type {t}"
    except Exception as e:
        return "FAIL " + _short(e).replace('"', "")

# where the source lives -> runtime; how it authenticates -> best option first
RUNTIME = {"on-prem": "Self-hosted IR", "azure-private": "Managed VNet IR + PE", "azure-public": "Azure IR",
           "saas": "Azure IR", "other-cloud": "Azure IR (or SHIR)"}
AUTH = {"SqlServer": "SQL/Windows auth, pwd in KV", "AzureSqlDatabase": "managed identity",
        "Oracle": "user + pwd in KV, driver on IR", "PostgreSql": "user + pwd in KV (or Entra)",
        "Sftp": "SSH key in KV", "AmazonS3": "access key in KV, rotate",
        "RestService": "OAuth2 client creds, KV", "Salesforce": "OAuth connected app, KV",
        "AzureBlobFS": "managed identity + data role", "Snowflake": "key pair, key in KV",
        "SapTable": "SAP user in KV, SAP .NET on IR", "CosmosDb": "managed identity + data role"}

def plan_runtime(name, ls_type, where):
    return f"{name:22} {ls_type:16} {RUNTIME[where]:20} {AUTH[ls_type]}"
