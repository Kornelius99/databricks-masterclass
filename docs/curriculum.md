# Curriculum

10 prerequisites, 30 core lessons and 10 end-to-end projects. Azure, AWS and GCP are covered equally.

## How every lesson works
- Hook → concept → real code and real output → the trap → the production version → 10 interview questions → homework.
- Every number spoken in a video comes from the code that ran on screen.
- Databricks-only features (workspace UI, Unity Catalog, Lakeflow, Auto Loader, serverless, Genie) are shown in Databricks Free Edition.
- Cloud lessons (ADLS, S3, GCS, IAM, Event Hubs, Kinesis, Pub/Sub) show the same pipeline on all three clouds.

## Part 1: Prerequisites (P01 to P10)
| # | Lesson | Runs on screen |
|---|---|---|
| P01 | SQL foundations: SELECT, WHERE, NULL, GROUP BY, HAVING, JOINs, reconciling a report | Spark SQL |
| P02 | Advanced SQL: CTEs, sub-queries, window functions, dedup, P01 homework answers | Spark SQL |
| P03 | Python foundations: variables, lists, dicts, loops, functions, errors | Python |
| P04 | Python for data: files, CSV/JSON, pandas basics, exceptions, logging | Python |
| P05 | Database design: keys, normalisation, star schema, facts and dimensions | Spark SQL |
| P06 | Data engineering fundamentals: ETL vs ELT, batch, incremental loads, CDC, idempotency | Python + SQL |
| P07 | Big data fundamentals: why one machine isn't enough, partitions, parallelism | PySpark (local) |
| P08 | Cloud fundamentals: storage, compute, identity, networking on Azure, AWS and GCP side by side | Diagrams + CLI scripts |
| P09 | Git, Linux and dev tools: terminal, git branches, pull requests, virtual envs | Shell |
| P10 | Data formats and project setup: CSV, JSON, Parquet, Avro, Delta, file sizes | PySpark + Delta |

## Part 2: Core masterclass (Days 1 to 30)
| Module | Days | Content |
|---|---|---|
| 1 Fundamentals | 1 to 3 | Lakehouse; control plane vs data plane; Free Edition workspace, notebooks, compute, SQL warehouses |
| 2 PySpark | 4 to 6 | SparkSession, DataFrames, schemas, lazy evaluation; transformations, joins, windows, nulls |
| 3 Spark internals | 7 to 9 | Driver/executors, jobs/stages/tasks, shuffle, broadcast, skew, AQE, reading plans |
| 4 Databricks SQL | 10 to 12 | Catalogs/schemas/views; advanced SQL; SQL and PySpark together |
| 5 Delta Lake | 13 to 15 | Transaction log, ACID, schema enforcement; MERGE, time travel, OPTIMIZE, VACUUM; medallion, SCD1/2 |
| 6 Production pipelines | 16 to 18 | Incremental ingestion and CDC; Lakeflow jobs, dependencies, retries; data quality, tests, logging |
| 7 Clouds (equal) | 19 to 21 | Day 19 Azure (ADLS Gen2, Entra, Key Vault, Event Hubs, ADF); Day 20 AWS (S3, IAM, Secrets Manager, Kinesis, Glue); Day 21 GCP (GCS, IAM, Secret Manager, Pub/Sub, BigQuery). Same pipeline on all three. |
| 8 Governance | 22 to 23 | Unity Catalog: metastore, catalogs, external locations, grants; row filters, column masks, lineage, audit |
| 9 Optimisation | 24 to 25 | File sizes, partitioning vs liquid clustering, Photon, join tuning; compute sizing, serverless, cost |
| 10 Streaming | 26 to 27 | Structured Streaming, checkpoints, watermarks, late data; Kafka / Event Hubs / Kinesis / Pub/Sub into Delta |
| 11 AI and ML | 28 | MLflow lifecycle, model training and serving, vector search, Genie, agents |
| 12 Architecture | 29 | Designing an enterprise lakehouse: security, DR, environments, cost, stakeholder questions |
| 13 Capstone | 30 | One platform end to end, presented as an interview walkthrough |

## Part 3: Projects
Ten end-to-end projects, from beginner to architect. Full specifications: [projects.md](projects.md).

## Weekly Hiring Radar
A short weekly segment on real Databricks and data engineering job postings across regions: must-have vs nice-to-have skills,
and the questions candidates report. Employer requirements, recruiter opinions and individual anecdotes are kept clearly separate.
