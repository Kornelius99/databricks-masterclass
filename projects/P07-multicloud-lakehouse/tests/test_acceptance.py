"""Acceptance tests: the pipeline, its portability across clouds, DR replication, and infrastructure policy."""
import copy
import glob
import os
import re

import pytest
import yaml
from pyspark.sql import functions as F

from fleet import config, pipeline, replicate

ROOT = os.path.join(os.path.dirname(__file__), "..")
CONFIG_DIR = os.path.join(ROOT, "config")
TF = os.path.join(ROOT, "infra", "terraform")


# ---------------------------------------------------------------- the pipeline
def test_every_reading_is_accounted_for(built):
    t, runs = built["truth"], built["runs"]
    assert sum(r["bronze"] for r in runs) == t["readings"] + t["resent"] + t["no_device"]
    assert sum(r["quarantined"] for r in runs) == t["glitches"] + t["no_device"]
    assert built["src"].read("silver_telemetry").count() == t["readings"] - t["glitches"]


def test_overheating_is_detected_as_one_event_per_episode(built):
    ev = {r.device_id: r.readings for r in built["src"].read("gold_overheat_events").collect()}
    assert ev == built["truth"]["overheat"]


def test_hourly_gold_covers_every_truck_and_hour(built):
    g = built["src"].read("gold_device_hourly")
    assert g.count() == 30 * 48
    assert g.agg(F.sum("readings")).first()[0] == built["src"].read("silver_telemetry").count()


# ---------------------------------------------------------------- portability
@pytest.mark.parametrize("env", ["azure", "aws", "gcp"])
def test_every_cloud_config_is_valid(env):
    e = config.load(env, CONFIG_DIR)
    assert e.storage_root.startswith(config.SCHEMES[e.cloud]) and e.dr_storage_root.startswith(config.SCHEMES[e.cloud])
    assert e.region != e.dr_region and e.catalog and e.dr_catalog


@pytest.mark.parametrize("change, message", [
    (lambda c: c.update(storage_root="s3://wrong-cloud/fleet"), "must start with abfss://"),
    (lambda c: c.update(region="westeurope"), "outside data_residency"),
    (lambda c: c["dr"].update(region="uaenorth"), "different region"),
    (lambda c: c.pop("catalog"), "missing"),
])
def test_a_bad_config_is_rejected(change, message):
    with open(os.path.join(CONFIG_DIR, "azure.yml")) as f:
        raw = yaml.safe_load(f)
    bad = copy.deepcopy(raw)
    change(bad)
    with pytest.raises(config.ConfigError, match=message):
        config.validate(bad, "azure")


def test_source_code_has_no_cloud_specific_paths():
    pattern = re.compile(r"abfss://|s3a?://|gs://|dbfs:/|/Volumes/|\.dfs\.core\.windows\.net|amazonaws\.com")
    for path in glob.glob(os.path.join(ROOT, "src", "**", "*.py"), recursive=True):
        if path.endswith("config.py"):          # the one place that knows the schemes
            continue
        for i, line in enumerate(open(path), 1):
            assert not pattern.search(line), f"{path}:{i}: {line.strip()}"


# ---------------------------------------------------------------- disaster recovery
def test_dr_copy_matches_primary_after_every_run(built):
    assert all(replicate.verify(built["src"], built["dst"]).values())


def test_dr_replication_is_incremental(built):
    first, second = built["reps"]
    s1 = next(r for r in first if r["table"] == "silver_telemetry")
    s2 = next(r for r in second if r["table"] == "silver_telemetry")
    assert s1["from"] is None                                        # initial copy
    assert s2["from"] == s1["to"] and s2["changes"] == built["runs"][1]["inserted"]   # only day 2's rows
    again = replicate.replicate_all(built["src"], built["dst"])
    assert all(r["changes"] == 0 for r in again)


def test_dr_replicates_deletes_too(built):
    src, dst = built["src"], built["dst"]
    src.delta("silver_telemetry").delete("device_id = 'TRK030' AND ts < '2026-11-30 01:00:00'")
    r = replicate.replicate_table(src, dst, "silver_telemetry")
    assert r["changes"] == 12
    assert dst.read("silver_telemetry").where("device_id = 'TRK030' AND ts < '2026-11-30 01:00:00'").count() == 0
    assert replicate.verify(src, dst)["silver_telemetry"]


def test_failover_the_secondary_serves_the_same_answers(built):
    p = sorted((r.device_id, r.hour, r.readings) for r in built["src"].read("gold_device_hourly").collect())
    s = sorted((r.device_id, r.hour, r.readings) for r in built["dst"].read("gold_device_hourly").collect())
    assert p == s


# ---------------------------------------------------------------- infrastructure as code: policy checks
def _tf():
    import hcl2
    out = {}
    for f in glob.glob(os.path.join(TF, "**", "*.tf"), recursive=True):
        with open(f) as fh:
            out[os.path.relpath(f, TF)] = hcl2.load(fh)
    return out


def _resources(tf, rtype):
    for f, doc in tf.items():
        for block in doc.get("resource", []):
            if rtype in block:
                yield f, block[rtype]


def test_storage_is_never_public_and_always_encrypted():
    tf = _tf()
    az = [b for _, r in _resources(tf, "azurerm_storage_account") for b in r.values()]
    assert az and all(b["allow_nested_items_to_be_public"] is False and b["min_tls_version"] == "TLS1_2"
                      and b["shared_access_key_enabled"] is False for b in az)
    pab = [b for _, r in _resources(tf, "aws_s3_bucket_public_access_block") for b in r.values()]
    assert pab and all(all(b[k] is True for k in ["block_public_acls", "block_public_policy", "ignore_public_acls",
                                                   "restrict_public_buckets"]) for b in pab)
    assert list(_resources(tf, "aws_s3_bucket_server_side_encryption_configuration"))
    gcs = [b for _, r in _resources(tf, "google_storage_bucket") for b in r.values()]
    assert gcs and all(b["public_access_prevention"] == "enforced" and b["uniform_bucket_level_access"] is True for b in gcs)


def test_every_environment_uses_the_shared_unity_catalog_module():
    tf = _tf()
    for env in ["azure-dev", "aws-prod", "gcp-dev"]:
        mods = tf[os.path.join("envs", env, "main.tf")].get("module", [])
        sources = [v["source"] for m in mods for v in m.values()]
        assert "../../modules/unity_catalog" in sources, env


def test_no_secrets_in_infrastructure_code():
    secret = re.compile(r'(password|secret|token|client_secret|access_key)\s*=\s*"[^"$]', re.I)
    for f in glob.glob(os.path.join(TF, "**", "*"), recursive=True):
        if os.path.isfile(f):
            assert not secret.search(open(f).read()), f


def test_every_variable_is_typed_and_documented_and_providers_are_pinned():
    for f, doc in _tf().items():
        for block in doc.get("variable", []):
            for name, v in block.items():
                assert "type" in v and v.get("description"), f"{f}: variable {name}"
        for t in doc.get("terraform", []):
            for rp in t.get("required_providers", []):
                for name, spec in rp.items():
                    assert spec.get("version"), f"{f}: provider {name} not pinned"


def test_bundle_targets_cover_three_clouds_and_prod_runs_as_a_service_principal():
    with open(os.path.join(ROOT, "deploy", "databricks.yml")) as f:
        b = yaml.safe_load(f)
    t = b["targets"]
    assert {v["variables"]["fleet_env"] for v in t.values()} == {"azure", "aws", "gcp"}
    for name, v in t.items():
        assert os.path.exists(os.path.join(CONFIG_DIR, f"{v['variables']['fleet_env']}.yml")), name
    prod = [v for v in t.values() if v.get("mode") == "production"]
    assert prod and all("service_principal_name" in v.get("run_as", {}) for v in prod)
