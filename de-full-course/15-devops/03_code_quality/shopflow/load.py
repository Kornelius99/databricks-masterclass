import json
import os
import datetime
from typing import List

def load_orders(path, filter = None):
    rows=[]
    with open(path) as f:
        for line in f:
            r = json.loads(line)
            if filter is None or r["status"] in filter:
                rows.append(r)
    total = sum([float(r["amount"]) for r in rows])   # a bad amount must fail loudly
    return rows,total
