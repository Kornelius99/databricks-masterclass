# P07 interview kit: multi-cloud lakehouse

## The two-minute story
> "I built the platform layer for a group whose subsidiaries were on Azure, AWS and GCP. Terraform creates each workspace and its
> storage with a per-cloud module, and one shared Unity Catalog module creates the storage credential, external locations, catalog,
> schemas, volume, grants and the service principal the jobs run as, so governance is identical everywhere. The pipeline code has no
> paths at all; everything that differs lives in a validated YAML config, including data-residency rules, and a test fails the build
> if anyone hard-codes a bucket. One Asset Bundle deploys to all three clouds; prod runs as a service principal, and CI logs in with
> OIDC so there are no stored keys. For DR, I replicate every table to a second region incrementally with Change Data Feed and verify
> with a checksum after every run. Policy tests on the Terraform stop public buckets, unencrypted storage and secrets in code."

## CV bullets
- Designed a multi-cloud Databricks platform (Azure, AWS, GCP) with Terraform: per-cloud workspace modules and a shared Unity Catalog module for identical governance.
- Made pipelines cloud-agnostic through validated config (URI schemes, data-residency regions), enforced by a test that blocks hard-coded paths.
- Implemented incremental cross-region DR with Delta Change Data Feed (including deletes) and checksum verification; RPO 1 hour.
- Built CI/CD with GitHub Actions OIDC (no stored credentials), Terraform validation and policy-as-code tests (no public storage, encryption, pinned providers).

## Questions you'll get

**Why would anyone run Databricks on three clouds?**
Usually not by choice: acquisitions, a subsidiary's existing contract, data residency, or a customer who requires a cloud. The goal
is then to make three clouds look like one platform: same code, same governance model, same deployment, and only config that differs.

**What actually differs between clouds in Databricks?**
Storage URIs (abfss, s3, gs), how Unity Catalog gets to storage (Azure access connector managed identity, AWS IAM role with an external
id, GCP service account), workspace creation (Azure resource vs account-level API on AWS/GCP), networking (VNet injection, customer-managed
VPC, Private Link variants), node types, and secret backends. Unity Catalog SQL, Delta, jobs and bundles are the same.

**How does Unity Catalog reach your S3 bucket?**
A storage credential wraps an IAM role. The role trusts the Databricks UC master role, limited by your account id as the external id,
and has a policy on your buckets. An external location ties a URL prefix to that credential. Then catalogs, schemas or volumes use locations under it.

**How does CI deploy without secrets?**
OIDC. GitHub issues a short-lived token for the workflow run; the cloud and Databricks trust tokens from that repo and branch (workload
identity federation) and map them to a service principal. Nothing long-lived is stored, so nothing can leak. Prod deploys also need a reviewer through a protected GitHub environment.

**Your DR approach and its trade-offs?**
CDF replication: after each load, read the changes since the last replicated version, keep the newest change per key, and MERGE them
into the secondary, deletes included. It's incremental, works with open-source Delta and across clouds, and I verify with counts and a
checksum. Trade-offs: it needs business keys and CDF enabled, and RPO equals the schedule. On Databricks, DEEP CLONE does the same
incrementally with less code; Delta Sharing avoids copying when you only need read access in the other region.

**What's RPO vs RTO here?**
RPO is how much data you can lose: one hour, because replication runs after each hourly load. RTO is how long to recover: switch the
config to the DR block, deploy the bundle to the DR workspace, and point landing there, about two hours with practice.

**How do you enforce standards on Terraform?**
Tests that parse the HCL: storage must block public access and use encryption, every variable has a type and description, providers are
pinned, there are no secret-looking literals, and every environment uses the shared UC module. In bigger teams: OPA/Conftest, Sentinel, or Checkov in CI.
