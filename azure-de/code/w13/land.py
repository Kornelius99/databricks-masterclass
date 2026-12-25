import sys, json, os, shutil
sys.path.insert(0, "/home/user/py-courses/azure_de/work"); import rideflow
day = sys.argv[1]; root = sys.argv[2]; os.makedirs(root, exist_ok=True)
rows = [t for t in rideflow.trips() if str(t["updated_at"])[:10] == day]
with open(f"{root}/trips_{day}.json", "w") as f:
    for t in rows: f.write(json.dumps({k: (str(v) if k == "updated_at" else v) for k, v in t.items() if k in ("trip_id","city","status","fare_gbp","updated_at")}) + "\n")
print(day, len(rows))
