# P07 · One lakehouse, three clouds: Terraform, bundles and disaster recovery

**Level:** senior / platform engineer · **Stack:** Terraform (azurerm, aws, google, databricks), Databricks Asset Bundles, Unity Catalog, Delta Change Data Feed, GitHub Actions OIDC · **Runs on:** laptop (pipeline, DR, policy tests); clouds via Terraform

A logistics company runs trucks in three countries. Its subsidiaries are on **Azure**, **AWS** and **GCP**, and the group wants one
data platform, not three. Each country's telemetry must **stay in-country**, and the platform must survive a **region outage**.

This project is the platform engineer's version of a data project: the pipeline is deliberately simple (truck telemetry → hourly
gold and overheating alerts), and the work is everything around it.

| Question | Answer in this repo |
|---|---|
| How does the same code run on three clouds? | `config/<env>.yml` holds every path, region and catalog; the code has none (a test scans for `abfss://`, `s3://`, `gs://`, `/Volumes/`) |
| How are workspaces, storage and permissions created? | Terraform: one workspace module per cloud + **one shared Unity Catalog module** |
| How is the code deployed? | One Databricks Asset Bundle, targets `azure_dev`, `gcp_dev`, `aws_prod`; prod runs as a service principal |
| How do you stop a public bucket or a leaked key? | Policy tests on the Terraform: no public storage, encryption on, no secrets, pinned providers, documented variables |
| How does CI log in? | OIDC / workload identity federation: no stored cloud keys or Databricks tokens |
| What if a region goes down? | Incremental replication to a second region with Change Data Feed, verified by checksum after every run |
| Data residency? | Config validation refuses a region (or DR region) outside the allowed list |

## Architecture

```mermaid
flowchart TB
  subgraph TF[Terraform]
    AZ[modules/azure_workspace<br>ADLS Gen2 · access connector · workspace]
    AW[modules/aws_workspace<br>S3 · IAM role for UC · workspace]
    GC[modules/gcp_workspace<br>GCS · workspace]
    UC[modules/unity_catalog<br>credential · external locations · catalog · schema · volume · grants · jobs SP]
    AZ --> UC
    AW --> UC
    GC --> UC
  end
  subgraph CODE[Same code everywhere]
    CFG[config/azure.yml · aws.yml · gcp.yml · local.yml] --> P[fleet.pipeline<br>bronze → silver → gold]
    P --> R[fleet.replicate<br>CDF → MERGE into DR region<br>verify checksum]
  end
  B[deploy/databricks.yml<br>targets per cloud] --> CODE
  CI[GitHub Actions · OIDC<br>test → terraform validate → bundle deploy] --> B
  CI --> TF
```

## Run it locally
```bash
pip install -r ../../requirements.txt -r requirements.txt
export PYTHONPATH=src FLEET_ROOT=$PWD/.fleet FLEET_ENV=local
python -m fleet.generate --landing .fleet/landing
python -m fleet.pipeline           # reads config/local.yml
python -m fleet.replicate          # copies to the "DR region" folder and verifies
pytest

# Terraform (needs the terraform CLI)
terraform fmt -check -recursive infra/terraform
terraform -chdir=infra/terraform/envs/azure-dev init -backend=false && terraform -chdir=infra/terraform/envs/azure-dev validate
```

## Results (48 hours, 30 trucks)
```
day 1   24 files  8,738 rows  18 quarantined  8,624 readings   DR: initial copy, verify = True
day 2   24 files  8,738 rows  17 quarantined  8,625 readings   DR: copied 8,625 changes only, verify = True
rerun                                                           DR: 0 changes
```
- **17,249 readings** kept, **192 re-sent** readings dropped, **31 sensor glitches** (−999 / 999 °C) and **4 readings without a truck id** quarantined.
- **2 overheating episodes** found with a gaps-and-islands window: TRK007 (4 readings, peak 118.8 °C) and TRK019 (3 readings, peak 117.8 °C).
- DR replication copies **only the new versions** (day 2: 8,625 rows, not 17,249), **replicates deletes**, and the secondary returns the same gold.

## Acceptance checks (`pytest`, 20 tests)
| Area | Tests |
|---|---|
| Pipeline | every reading accounted for · one overheat event per episode · every truck and hour in gold |
| Portability | azure / aws / gcp configs valid (3) · bad config rejected: wrong cloud scheme, region outside residency, DR in same region, missing key (4) · **no cloud-specific path in `src/`** |
| Disaster recovery | DR matches primary after every run · replication is incremental · deletes are replicated · failover gives the same answers |
| Infrastructure policy | storage never public and always encrypted (Azure, S3, GCS) · every env uses the shared UC module · no secrets in infra code · variables typed and documented, providers pinned · bundle covers 3 clouds and prod runs as a service principal |

**What was verified where:** `terraform fmt` and HCL parsing run locally and in the tests. `terraform validate` needs the provider
registry, so it runs in the CI template ([`ci/deploy.yml`](ci/deploy.yml)). Nothing here was applied to a real cloud account:
apply it in your own sandbox subscription/account and destroy it after.

## Make it yours
- Add Azure Private Link / AWS PrivateLink / GCP Private Service Connect to the workspace modules.
- Replace the CDF replicator with `DEEP CLONE` on Databricks and compare cost and lag.
- Share gold across clouds with **Delta Sharing** instead of copying it.
- Add a `terraform plan` comment on pull requests, and drift detection on a schedule.

## Files
`config/` per-cloud settings · `src/fleet/` pipeline, replication, config · `infra/terraform/` modules and envs · `deploy/` bundle ·
`ci/deploy.yml` CI/CD template · `docs/dr_runbook.md` failover plan · [INTERVIEW.md](INTERVIEW.md) · [docs/data_dictionary.md](docs/data_dictionary.md)
