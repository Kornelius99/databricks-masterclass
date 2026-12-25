"""MODEL of Unity Catalog privilege checks (teaching aid; real checks run in Databricks).
Rules modelled: to read catalog.schema.table you need USE CATALOG on the catalog, USE SCHEMA on the schema,
and SELECT on the table or inherited from schema/catalog. Owners have all privileges on what they own.
Grants on a schema/catalog apply to tables created later too (inheritance). Groups are expanded."""
NEEDS = {"read": "SELECT", "write": "MODIFY", "create": "CREATE TABLE"}

class UC:
    def __init__(self, groups=None):
        self.grants = set(); self.owners = {}; self.groups = groups or {}; self.masks = {}
    def grant(self, priv, obj, principal): self.grants.add((priv, obj, principal)); return self
    def revoke(self, priv, obj, principal): self.grants.discard((priv, obj, principal)); return self
    def _who(self, user): return {user} | {g for g, m in self.groups.items() if user in m}
    def _has(self, user, priv, obj):
        who = self._who(user); parts = obj.split(".")
        for i in range(len(parts), 0, -1):
            o = ".".join(parts[:i])
            if self.owners.get(o) in who: return True
            if any((p, o, w) in self.grants for p in (priv, "ALL PRIVILEGES") for w in who): return True
        return False
    def check(self, user, action, table):
        cat, sch, _ = table.split("."); who = self._who(user)
        if not self._has(user, "USE CATALOG", cat): return f"PERMISSION_DENIED: User does not have USE CATALOG on Catalog '{cat}'"
        if not self._has(user, "USE SCHEMA", f"{cat}.{sch}"): return f"PERMISSION_DENIED: User does not have USE SCHEMA on Schema '{cat}.{sch}'"
        priv = NEEDS[action]
        target = f"{cat}.{sch}" if action == "create" else table
        if not self._has(user, priv, target): return f"PERMISSION_DENIED: User does not have {priv} on {'Schema' if action == 'create' else 'Table'} '{target}'"
        return "OK"
    def mask(self, table, column, allowed_group): self.masks[(table, column)] = allowed_group
    def read_row(self, user, table, row):
        if self.check(user, "read", table) != "OK": return self.check(user, "read", table)
        return {c: (v if (table, c) not in self.masks or self.masks[(table, c)] in self._who(user) else "***MASKED***") for c, v in row.items()}

def check_policy(policy, cluster):
    """A MODEL of cluster-policy validation: fixed / range / allowlist / unlimited-with-default."""
    errs, out = [], dict(cluster)
    for key, rule in policy.items():
        v = cluster.get(key)
        t = rule["type"]
        if t == "fixed":
            if v is not None and v != rule["value"]: errs.append(f"{key}: must be {rule['value']!r} (got {v!r})")
            out[key] = rule["value"]
        elif t == "range":
            if v is None: out[key] = rule.get("defaultValue"); continue
            if "maxValue" in rule and v > rule["maxValue"]: errs.append(f"{key}: {v} > max {rule['maxValue']}")
            if "minValue" in rule and v < rule["minValue"]: errs.append(f"{key}: {v} < min {rule['minValue']}")
        elif t == "allowlist":
            if v not in rule["values"]: errs.append(f"{key}: {v!r} not in {rule['values']}")
    return errs, out
