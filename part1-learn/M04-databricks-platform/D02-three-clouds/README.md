# D02: The same lakehouse on Azure, AWS and Google Cloud

Part of the Databricks Masterclass full course ([course map](../../../docs/full-course.md)).

## Run it
```bash
python lesson.py
```
Every output in the video comes from this file. On Databricks, paste it into a notebook and delete the local Spark block.

## What stays the same
- **Notebooks**, **Spark** and **PySpark** code
- **Delta Lake** tables, MERGE, time travel
- **Unity Catalog**: catalog.schema.table, grants, lineage
- **Lakeflow Jobs** and **declarative pipelines**, **SQL warehouses**

## What changes: the cloud around Databricks

| Job | Azure | AWS | Google Cloud |
|---|---|---|---|
| Storage | ADLS Gen2 | S3 | Cloud Storage |
| Path | abfss:// | s3:// | gs:// |
| Identity | Managed id | IAM role | Service account |
| Secrets | Key Vault | Secrets Manager | Secret Manager |
| Streaming in | Event Hubs | Kinesis | Pub/Sub |
| Cloud orchestrator | Data Factory | Step Functions | Cloud Composer |
| Warehouse next door | Fabric | Redshift | BigQuery |

## Secrets and streams: same pattern everywhere
- Secrets: **dbutils.secrets.get(scope, key)** on every cloud
- Azure scopes can be backed by **Key Vault**; AWS and GCP use Databricks scopes
- Databricks **redacts** secret values in notebook output
- Streams: **Event Hubs** (Kafka API), **Kinesis**, **Pub/Sub** connectors → the same **Delta bronze** table

## Where the clouds really differ
- **Networking**: private connectivity, VNet / VPC injection, firewalls
- **Identity**: Entra ID vs IAM vs Google IAM, and who can create what
- **Cost**: VM prices, storage and egress differ by cloud and region
- **Ecosystem**: what the rest of the company already runs on

## Interview questions
- **How does Databricks reach your storage?** A storage credential (cloud identity) + an external location
- **Why not keys in notebooks?** Leaked, never rotated, no audit. Use identities and secret scopes
- **Moving from Azure to AWS: what changes?** Storage paths, identity, secrets backend, networking
- **What doesn't change?** Spark code, Delta, Unity Catalog, jobs
- **How do you keep one codebase for 3 clouds?** Config for roots, table names, no hard-coded paths

## Next: MLflow for data engineers
- Track experiments, register models, **score in batch with Spark**
- And the **wrong output** most first pipelines produce
