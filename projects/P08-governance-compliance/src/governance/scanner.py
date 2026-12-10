"""Find personal data where the policy says there isn't any. Free-text columns are the usual leak."""
from __future__ import annotations

from pyspark.sql import functions as F

from governance.lake import Lake

PATTERNS = {
    "email": r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}",
    "national_id": r"\b\d{3}-\d{2}-\d{4}\b",
    "phone": r"\+\d{6,}|\b0\d{2}[ -]\d{3}[ -]\d{4}\b",
}
SAFE_FOR_PII = {"confidential", "restricted"}


def scan(lake: Lake, p: dict, sample: int = 5000) -> list[dict]:
    findings = []
    for table, spec in p["tables"].items():
        if not lake.exists(table):
            continue
        df = lake.read(table).limit(sample)
        strings = [f.name for f in df.schema.fields if f.dataType.simpleString() == "string"]
        for col in strings:
            cls = spec["columns"].get(col, {}).get("class", "unclassified")
            counts = df.select(*[F.sum(F.col(col).rlike(rx).cast("int")).alias(k) for k, rx in PATTERNS.items()]).first().asDict()
            hits = {k: v for k, v in counts.items() if v}
            if hits and cls not in SAFE_FOR_PII:
                findings.append({"table": table, "column": col, "classification": cls, "hits": hits,
                                 "recommendation": "restricted" if "national_id" in hits else "confidential"})
        for col in df.columns:
            if col not in spec["columns"]:
                findings.append({"table": table, "column": col, "classification": "unclassified", "hits": {},
                                 "recommendation": "classify it"})
    return findings
