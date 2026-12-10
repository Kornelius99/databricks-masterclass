"""Load and check the semantic model."""
from __future__ import annotations

import os
import re

import yaml

DEFAULT = os.path.join(os.path.dirname(__file__), "..", "..", "semantic", "model.yml")


class SemanticError(Exception):
    pass


def load(path: str | None = None) -> dict:
    with open(path or DEFAULT) as f:
        m = yaml.safe_load(f)
    validate(m)
    return m


def validate(m: dict) -> None:
    aliases = set(m["tables"])
    for kind in ("metrics", "dimensions"):
        for name, spec in m[kind].items():
            used = set(re.findall(r"\b([a-z])\.\w+", spec["sql"]))
            if used - aliases:
                raise SemanticError(f"{kind[:-1]} {name} uses unknown table alias {sorted(used - aliases)}")
            if not spec.get("synonyms"):
                raise SemanticError(f"{kind[:-1]} {name} has no synonyms")
            for col in m["pii"]["columns"]:
                if kind == "dimensions" and col in spec["sql"]:
                    raise SemanticError(f"dimension {name} exposes personal data column {col}")
    for name, spec in m["metrics"].items():
        if not spec.get("description") or not spec.get("owner"):
            raise SemanticError(f"metric {name} needs a description and an owner")


def catalog(m: dict, values: dict[str, list[str]]) -> dict:
    """What the planner may use: names, meanings and the allowed filter values. Never table or column names."""
    return {"metrics": {k: {"description": v["description"], "synonyms": v["synonyms"]} for k, v in m["metrics"].items()},
            "dimensions": {k: {"synonyms": v["synonyms"], **({"values": values[k]} if k in values else {})}
                           for k, v in m["dimensions"].items()},
            "unsupported": m["unsupported"]}


def dimension_values(spark, m: dict, resolve) -> dict[str, list[str]]:
    """Distinct values of filterable dimensions, read once at start-up (used to recognise 'north', 'online', ...)."""
    out = {}
    for name, d in m["dimensions"].items():
        if d.get("filterable"):
            alias, col = d["sql"].split(".")
            rows = spark.sql(f"SELECT DISTINCT {col} AS v FROM {resolve(m['tables'][alias]['name'])} ORDER BY v").collect()
            out[name] = [str(r.v) for r in rows]
    return out
