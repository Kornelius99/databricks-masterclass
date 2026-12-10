"""One codebase, any cloud: everything that differs between clouds lives in config/<env>.yml.

The pipeline never contains a path, a bucket, a region or a URI scheme. A test scans src/ to keep it that way.
"""
from __future__ import annotations

import os
import re
from dataclasses import dataclass

import yaml

SCHEMES = {"azure": "abfss://", "aws": "s3://", "gcp": "gs://", "local": "/"}
REQUIRED = ["cloud", "region", "data_residency", "landing", "storage_root", "catalog", "dr"]


class ConfigError(ValueError):
    pass


@dataclass(frozen=True)
class Env:
    name: str
    cloud: str
    region: str
    landing: str
    storage_root: str
    catalog: str | None
    secret_scope: str | None
    dr_region: str
    dr_storage_root: str
    dr_catalog: str | None


def _expand(value):
    if isinstance(value, str):
        def sub(m):
            if m.group(1) not in os.environ:
                raise ConfigError(f"environment variable {m.group(1)} is not set")
            return os.environ[m.group(1)]
        return re.sub(r"\$\{(\w+)\}", sub, value)
    if isinstance(value, dict):
        return {k: _expand(v) for k, v in value.items()}
    if isinstance(value, list):
        return [_expand(v) for v in value]
    return value


def validate(raw: dict, name: str = "?") -> Env:
    missing = [k for k in REQUIRED if k not in raw]
    if missing:
        raise ConfigError(f"{name}: missing {missing}")
    cloud = raw["cloud"]
    if cloud not in SCHEMES:
        raise ConfigError(f"{name}: unknown cloud {cloud}")
    scheme = SCHEMES[cloud]
    for key, path in [("landing", raw["landing"]), ("storage_root", raw["storage_root"]), ("dr.storage_root", raw["dr"]["storage_root"])]:
        if not str(path).startswith(scheme):
            raise ConfigError(f"{name}: {key} must start with {scheme} on {cloud}, got {path}")
    if raw["region"] not in raw["data_residency"]:
        raise ConfigError(f"{name}: region {raw['region']} is outside data_residency {raw['data_residency']}")
    if raw["dr"]["region"] not in raw["data_residency"]:
        raise ConfigError(f"{name}: DR region {raw['dr']['region']} is outside data_residency")
    if cloud != "local" and raw["dr"]["region"] == raw["region"]:
        raise ConfigError(f"{name}: DR must be in a different region")
    if raw["dr"]["storage_root"] == raw["storage_root"]:
        raise ConfigError(f"{name}: DR storage must differ from primary")
    return Env(name, cloud, raw["region"], raw["landing"], raw["storage_root"], raw["catalog"], raw.get("secret_scope"),
               raw["dr"]["region"], raw["dr"]["storage_root"], raw["dr"].get("catalog"))


def load(name: str | None = None, folder: str | None = None) -> Env:
    name = name or os.environ.get("FLEET_ENV", "local")
    folder = folder or os.path.join(os.path.dirname(__file__), "..", "..", "config")
    with open(os.path.join(folder, f"{name}.yml")) as f:
        return validate(_expand(yaml.safe_load(f)), name)
