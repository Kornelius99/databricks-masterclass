"""Local enforcement of the policy, plus the audit trail.

On Databricks, Unity Catalog enforces the compiled SQL and writes system.access.audit. Locally there is no UC, so SecureReader
applies the *same* rules with the *same* mask expressions. That lets tests prove what each person would see before anything is deployed.
"""
from __future__ import annotations

from datetime import datetime, timezone

from pyspark.sql import DataFrame
from pyspark.sql import functions as F

from governance import policy as pol
from governance.lake import Lake


class AccessDenied(PermissionError):
    pass


class SecureReader:
    def __init__(self, lake: Lake, p: dict):
        self.lake, self.p = lake, p

    def read(self, user: str, table: str, purpose: str = "unspecified", at: datetime | None = None) -> DataFrame:
        at = at or datetime.now(timezone.utc).replace(tzinfo=None)
        u = self.p["users"].get(user)
        groups = set(u["groups"]) if u else set()
        spec = self.p["tables"][table]
        if not groups & set(pol.table_readers(self.p, table)):
            self._audit(user, groups, table, purpose, at, "denied", 0, [], [], False)
            raise AccessDenied(f"{user} has no access to {table}")
        rf = spec.get("row_filter")
        df = self.lake.read(table)
        filtered = False
        if rf and not groups & set(rf["exempt"]):
            value = (u or {}).get(rf["by_user_attribute"])
            if value is None:
                self._audit(user, groups, table, purpose, at, "denied", 0, [], [], True)
                raise AccessDenied(f"{user} has no {rf['by_user_attribute']} attribute for the row filter on {table}")
            df = df.where(F.col(rf["column"]) == F.lit(value))
            filtered = True
        masked, hidden = [], []
        for col, cs in spec["columns"].items():
            how = pol.column_access(self.p, table, col, groups)
            if how == "masked":
                # bind the column to `v`, exactly like the parameter of the Unity Catalog mask function
                df = df.withColumn("v", F.col(col)).withColumn(col, F.expr(self.p["masks"][cs["mask"]])).drop("v")
                masked.append(col)
            elif how == "hidden":
                df = df.withColumn(col, F.lit(None).cast(df.schema[col].dataType))
                hidden.append(col)
        cols = list(spec["columns"])
        out = df.select(*cols)
        self._audit(user, groups, table, purpose, at, "allowed", out.count(), masked, hidden, filtered)
        return out

    def _audit(self, user, groups, table, purpose, at, decision, rows, masked, hidden, filtered):
        row = [(at, user, ",".join(sorted(groups)), table, purpose, decision, rows, ",".join(masked), ",".join(hidden), filtered)]
        df = self.lake.spark.createDataFrame(row, "event_time timestamp, user_name string, groups string, table_name string, "
                                                  "purpose string, decision string, rows_returned long, columns_masked string, "
                                                  "columns_hidden string, row_filter_applied boolean")
        self.lake.write(df, "audit_access_log", mode="append")
