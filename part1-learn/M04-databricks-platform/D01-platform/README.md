# D01: The Databricks platform explained

Part of the Databricks Masterclass full course ([course map](../../../docs/full-course.md)).

## Run it
```bash
python lesson.py
```
Every output in the video comes from this file. On Databricks, paste it into a notebook and delete the local Spark block.

## Spark is an engine. Databricks is the platform around it.
- **Spark** runs your code. It doesn't store, secure, schedule or share anything
- Teams also need **storage**, **permissions**, **scheduling**, **notebooks**, **SQL** and **ML**
- Databricks bundles them: **Spark + Delta Lake + Unity Catalog + Jobs + SQL + AI**
- Runs on **Azure, AWS or Google Cloud**, and looks almost the same on all three

## Control plane vs compute plane

|  |  |
|---|---|
| the web app you log in to | CLASSIC compute |
| notebooks and their code | VMs in YOUR cloud account |
| the job scheduler | SERVERLESS compute |
| cluster manager | run by Databricks for you |
| Unity Catalog metadata: |  |
| names, permissions, lineage | YOUR DATA |

## A tour of the workspace
- **Workspace**: folders, notebooks, files and **Git folders**
- **Catalog**: browse catalogs, schemas, tables, permissions and lineage
- **SQL Editor** and **Dashboards**: SQL and BI, for analysts too
- **Jobs & Pipelines**: schedule notebooks, scripts and declarative pipelines
- **Compute**: clusters and SQL warehouses

## Four kinds of compute
- **All-purpose**: interactive, shared by people in notebooks. Develop here
- **Jobs compute**: created for one job run, then terminated. Production, and cheaper
- **SQL warehouse**: built for SQL and BI tools
- **Serverless**: no cluster to configure, starts in seconds

## What you pay for
- **DBU** (Databricks Unit): the unit Databricks bills, per second of use
- The price per DBU depends on the **compute type** and plan
- **Classic**: DBUs **plus** your cloud provider's VM bill
- **Serverless**: the compute is included in the DBU price
- **Free Edition**: free, limited, serverless-only: perfect for this course

## Unity Catalog: three-level names
- Every table has a full name: **catalog.schema.table**
- **main.sales.orders** · **dev.sales.orders** · **prod.finance.invoices**
- Catalogs often split **environments** or **business units**
- Permissions are granted at any level, and inherited below it

## Start for free, today
- Sign up for **Databricks Free Edition** (no cloud account, no card)
- **Workspace > Import** the lesson notebook from the GitHub repo
- Attach **Serverless**, then **Run all**
- Open **Catalog** and find the table you just created

## Interview questions
- **Control plane vs compute plane?** Databricks runs the app and metadata; compute runs in your account or serverless
- **Where does the data live?** In your own cloud storage: ADLS, S3 or GCS
- **All-purpose vs jobs compute?** Interactive and shared vs one job run, cheaper
- **What is a DBU?** The unit Databricks bills, per second; price depends on compute type
- **What is a table in Unity Catalog?** Metadata (name, schema, grants) + files in storage

## Next: one lakehouse, three clouds
- The **same pipeline** on **Azure, AWS and GCP**
- What changes: **storage, identity, secrets, streaming**
- What doesn't: **your Spark code**
