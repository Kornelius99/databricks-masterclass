# Azure Data Engineering: End to End (Lakehouse Lab)

Code for the full course: about 8 hours, 68 videos, from Azure fundamentals to production.

## How the demos run (honest)
- No Azure subscription is needed. Storage code runs against **Azurite**, Microsoft's local storage emulator.
  The account key in `azde.py` is Azurite's published development key, not a secret.
- **Spark 4 + Delta Lake, DuckDB, PostgreSQL and SFTP** run locally, so every number in the videos comes from this code.
- ADF JSON, Bicep/Terraform, GitHub Actions and Azure DevOps YAML are shown as real configs. Models such as `uc_model.py` and `access_model.py` are labelled as models.
- Demo passwords such as `local-demo-only` belong to throwaway local servers.

## Setup
```bash
pip install -r code/requirements.txt
python code/setup_check.py
```

## Course map (video order)
### Section 0 · Start here
1. Start here: what data engineering is + how this course works
2. Cloud fundamentals for data engineers
3. Set up everything: Azure account + tools on Windows, macOS, Linux
4. Azure fundamentals hands-on: scopes, tags, cost, locks, policy

### Section 1 · Azure foundations
1. Azure for data engineers: the map
2. Azure infrastructure for data engineers: VNets, NSGs, VMs, load balancers
3. Identity & access: fixing the 403
4. Lab: 5 access tickets

### Section 2 · ADLS Gen2 storage
1. ADLS Gen2: the data lake
2. Storage account design: redundancy, lifecycle, recovery, immutability
3. Lake layout + performance: file sizes, partitions, pruning (timed in Spark)
4. Lake security + networking: keys vs SAS vs Entra, firewall, private endpoints

### Section 3 · Azure Data Factory
1. Azure Data Factory fundamentals
2. Control-flow activities + triggers in depth
3. Lab: ADF expressions + broken pipelines
4. Mapping data flows + SCD types 0, 1, 2 and 3
5. ADF patterns real teams use
6. Lab: run a metadata-driven platform
7. Linked services, runtimes + auth for every source
8. Relational sources: SQL Server, Oracle, PostgreSQL, MySQL
9. File sources: SFTP, S3, file shares, ADLS
10. File formats that break pipelines
11. Connections: on-prem, APIs, databases
12. SaaS + API sources: CRM, Dataverse, SharePoint, ServiceNow, SAP
13. NoSQL, warehouses + streams: Cosmos DB, MongoDB, Snowflake, BigQuery, Event Hubs
14. Sinks: upserts, safe reloads, fault tolerance, Azure → S3
15. Lab: connections that fail for real
16. ADF performance + monitoring: find the bottleneck, then fix it
17. Lab: six real sources, one control table, three tickets

### Section 4 · Databricks + medallion
1. Azure Databricks setup + Unity Catalog
2. Connecting Databricks to ADLS: the modern way and the legacy ways
3. Connecting Databricks to databases, secrets, ADF, Event Hubs and Power BI
4. Lab: Databricks + Unity Catalog tickets
5. Spark internals: jobs, stages, shuffles, joins and skew
6. Testing PySpark like production code (pytest, live)
7. Bronze: raw ingestion
8. Lab: payments API JSON into bronze
9. Declarative pipelines (Lakeflow / Spark Declarative Pipelines), live
10. Silver: clean & conform
11. Data contracts: agree it, check it, version it
12. Lab: silver tickets (MERGE, late data, quarantine, SCD2)
13. Gold: model & serve
14. Lab: gold tickets (missing dates, wrong averages, late dimensions, restated numbers)

### Section 5 · Synapse + Fabric decision
1. Synapse serverless SQL: query the lake, pay per data scanned
2. Synapse dedicated SQL pools: distributions, columnstore, data movement
3. Synapse vs Databricks vs Fabric: choosing, and migrating

### Section 6 · Orchestration + capstone
1. Orchestration end to end
2. Lab: backfills (parameters, idempotency, gaps, parallelism)
3. Migrating a warehouse: parallel run, reconcile, cut over
4. Part 1 capstone: RideFlow batch lakehouse

### Section 7 · Real-time scenarios (18 incidents)
1. Incidents 1: missing loads, duplicates, watermark gaps, bad releases
2. Incidents 2: Spark failures (driver OOM, tiny files, concurrent writes, skew)
3. Incidents 3: streaming lag and late events
4. Incidents 4: permissions, data exposure, regional outage, cost spike, SCD2 history

### Section 8 · Production
1. Real-time streaming: Event Hubs + Structured Streaming
2. CDC and incremental loads: watermarks vs CDC vs Change Data Feed
3. Security architecture end to end
4. CI/CD with GitHub Actions and Databricks Asset Bundles
5. CI/CD with Azure DevOps: ADF Git, publish, ARM parameter overrides
6. Infrastructure as code: Bicep vs Terraform, modules, state, drift
7. Monitoring and alerting: Log Analytics, KQL, system tables, no alert fatigue
8. Performance and cost: liquid clustering, file skipping, compute and storage costs
9. Disaster recovery and data ops: time travel, RESTORE, clones, VACUUM, runbooks
10. Working in a real data team: requirements, estimates, incidents, design docs
11. Five reference architectures and the system-design interview
12. Project: real-time smart-meter platform (bronze → silver → gold → alerts)
13. AI-ready data: metric definitions, documented tables, retrieval over runbooks, PII gates
14. Certifications and your study plan: DP-750, DP-700, Databricks

## Where the code is
| Folder / file | Used in |
|---|---|
| `azde.py`, `file_tools.py` | ADLS Gen2 on Azurite (Section 2) |
| `adf/`, `adf_local.py`, `adf_flow.py`, `adf_connect.py`, `d8_ingest.py`, `sources_local.py`, `saas_local.py`, `payments_api.py` | Data Factory, connections, metadata-driven ingestion (Section 3) |
| `rideflow.py`, `bronze_local.py`, `capstone_local.py`, `rideflow_job.py` | RideFlow data, medallion layers, capstone (Sections 4, 6) |
| `w10/` | PySpark unit tests. `transforms.py` contains a **deliberate bug** for the testing lesson |
| `w13/` | Spark Declarative Pipelines (`spark-pipelines run`) |
| `w14/` | Data contracts |
| `uc_model.py`, `access_model.py`, `netcheck.py` | Unity Catalog grants, RBAC/ACL and network troubleshooting models |
| `p2ci/` | Databricks Asset Bundle for the CI/CD lesson |

Questions: comment on the video with the chapter timestamp.
