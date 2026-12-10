"""Load, validate and compile the access policy (policy/policy.yml) into Unity Catalog SQL."""
from __future__ import annotations

import os

import yaml

LEVELS = ["public", "internal", "confidential", "restricted"]


class PolicyError(ValueError):
    pass


def load(path: str | None = None) -> dict:
    path = path or os.path.join(os.path.dirname(__file__), "..", "..", "policy", "policy.yml")
    with open(path) as f:
        p = yaml.safe_load(f)
    validate(p)
    return p


def validate(p: dict) -> None:
    groups = set(p["groups"])
    errors = []
    for name, g in p["groups"].items():
        if not g.get("owner"):
            errors.append(f"group {name} has no owner")
    for c in LEVELS:
        if c not in p["classifications"]:
            errors.append(f"classification {c} is not defined")
    for c, rule in p["classifications"].items():
        for g in rule.get("readers", []) + rule.get("masked_for", []):
            if g not in groups:
                errors.append(f"classification {c} names unknown group {g}")
        if set(rule.get("readers", [])) & set(rule.get("masked_for", [])):
            errors.append(f"classification {c}: a group can't be both reader and masked")
    for t, spec in p["tables"].items():
        if not spec.get("owner"):
            errors.append(f"table {t} has no owner")
        if not spec.get("retention"):
            errors.append(f"table {t} has no retention rule")
        for col, cs in spec["columns"].items():
            if cs.get("class") not in LEVELS:
                errors.append(f"{t}.{col}: missing or unknown classification {cs.get('class')}")
            rule = p["classifications"].get(cs.get("class"), {})
            if rule.get("masked_for") and cs.get("mask") not in p["masks"]:
                errors.append(f"{t}.{col}: {cs.get('class')} needs a mask")
        rf = spec.get("row_filter")
        if rf:
            if rf["column"] not in spec["columns"]:
                errors.append(f"{t}: row filter column {rf['column']} is not a column")
            for g in rf.get("exempt", []):
                if g not in groups:
                    errors.append(f"{t}: row filter exempts unknown group {g}")
    for u, spec in p.get("users", {}).items():
        for g in spec.get("groups", []):
            if g not in groups:
                errors.append(f"user {u} is in unknown group {g}")
    if errors:
        raise PolicyError("; ".join(errors))


def column_access(p: dict, table: str, column: str, user_groups: set[str]) -> str:
    """'clear', 'masked' or 'hidden' for this set of groups."""
    rule = p["classifications"][p["tables"][table]["columns"][column]["class"]]
    if user_groups & set(rule.get("readers", [])):
        return "clear"
    if user_groups & set(rule.get("masked_for", [])):
        return "masked"
    return "hidden"


def table_readers(p: dict, table: str) -> list[str]:
    """Groups that get SELECT on the table: they can see at least one column, clear or masked."""
    out = set()
    for cs in p["tables"][table]["columns"].values():
        rule = p["classifications"][cs["class"]]
        out |= set(rule.get("readers", [])) | set(rule.get("masked_for", []))
    return sorted(out)


# ------------------------------------------------------------------ compile to Unity Catalog SQL
def compile_sql(p: dict, catalog: str = "workspace.claims") -> str:
    """Idempotent SQL: run it after every policy change. Tags, grants, column masks and row filters."""
    out = [f"-- Generated from policy/policy.yml. Do not edit by hand.", f"USE CATALOG {catalog.split('.')[0]};", ""]
    for t, spec in p["tables"].items():
        full = f"{catalog}.{t}"
        out.append(f"-- {t} (owner: {spec['owner']})")
        out.append(f"ALTER TABLE {full} SET TAGS ('owner' = '{spec['owner']}', 'retention_days' = '{spec['retention']['days']}');")
        for col, cs in spec["columns"].items():
            out.append(f"ALTER TABLE {full} ALTER COLUMN {col} SET TAGS ('classification' = '{cs['class']}');")
        for g in table_readers(p, t):
            out.append(f"GRANT SELECT ON TABLE {full} TO `{g}`;")
        for col, cs in spec["columns"].items():
            rule = p["classifications"][cs["class"]]
            if set(rule.get("readers", [])) >= set(table_readers(p, t)):
                continue                                                        # everyone with SELECT sees it in clear: no mask
            fn = f"{catalog}.mask_{t}_{col}"
            readers = " OR ".join(f"is_account_group_member('{g}')" for g in rule.get("readers", [])) or "false"
            masked = " OR ".join(f"is_account_group_member('{g}')" for g in rule.get("masked_for", []))
            expr = p["masks"].get(cs.get("mask"), "NULL")
            case = f"CASE WHEN {readers} THEN v" + (f" WHEN {masked} THEN {expr}" if masked else "") + " ELSE NULL END"
            out.append(f"CREATE OR REPLACE FUNCTION {fn}(v {cs.get('type', 'STRING').upper()}) RETURN {case};")
            out.append(f"ALTER TABLE {full} ALTER COLUMN {col} SET MASK {fn};")
        rf = spec.get("row_filter")
        if rf:
            fn = f"{catalog}.rf_{t}"
            exempt = " OR ".join(f"is_account_group_member('{g}')" for g in rf["exempt"])
            out.append(f"CREATE OR REPLACE FUNCTION {fn}(v STRING) RETURN {exempt} OR EXISTS ("
                       f"SELECT 1 FROM {catalog}.user_attributes a WHERE a.user_name = current_user() "
                       f"AND a.attribute = '{rf['by_user_attribute']}' AND a.value = v);")
            out.append(f"ALTER TABLE {full} SET ROW FILTER {fn} ON ({rf['column']});")
        out.append("")
    return "\n".join(out)
