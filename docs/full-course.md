# Full course: what's inside

The **[Databricks Masterclass full course](https://www.youtube.com/watch?v=7xb9Ll8W7KU)** is one long video (about 5 hours 30 minutes) in two parts:

- **Part 1 · Learn**: SQL, Python, PySpark, the Databricks platform on Azure, AWS and GCP, performance,
  Delta Lake, streaming, security, MLflow and a final project.
- **Part 2 · Interview prep**: real senior data engineer questions, each answered with code that runs.

Every part is also on the channel as its own video, linked below. Some links are for scheduled videos;
they start working on their release date. Use the chapters in the video description to jump around.

# Part 1 · Learn

## Module 1: SQL for data engineers
- P01 SQL foundations (Spark SQL) · code: [prerequisites/P01-sql-foundations](../prerequisites/P01-sql-foundations)
- Deeper: SQL Full Course https://www.youtube.com/watch?v=bX4EJOyXi7o

## Module 2: Python for data
- Python essentials · Files, JSON and errors · pandas foundations · ETL pipeline · [video](https://www.youtube.com/watch?v=kgzLHT9w0kc)

## Module 3: PySpark fundamentals
- How Spark works · DataFrames · Aggregations and joins · Windows and Spark SQL · Cleaning and nested JSON · [video](https://www.youtube.com/watch?v=i47h763baNs)

## Module 4: The Databricks platform (new lessons)
- D01 What Databricks adds to Spark: control plane, compute types, DBUs, Unity Catalog names · code: [part1-learn/M04-databricks-platform/D01-platform](../part1-learn/M04-databricks-platform/D01-platform)
- D02 One lakehouse on Azure, AWS and Google Cloud: storage credentials, external locations, one pipeline for every cloud · code: [part1-learn/M04-databricks-platform/D02-three-clouds](../part1-learn/M04-databricks-platform/D02-three-clouds)

## Module 5: Spark performance
- Performance part 1 and 2 · [video](https://www.youtube.com/watch?v=i47h763baNs)

## Module 6: Delta Lake and streaming
- Writing data and Delta Lake · Structured Streaming basics · [video](https://www.youtube.com/watch?v=i47h763baNs)

## Module 7: Security and MLflow
- Security for data engineers · [video](https://www.youtube.com/watch?v=RTpsYb-ML6Y)
- D03 MLflow for data engineers (new lesson): track runs, register a champion, score with Spark into a gold table · code: [part1-learn/M07-security-and-mlflow/D03-mlflow](../part1-learn/M07-security-and-mlflow/D03-mlflow)

## Module 8: Final project
- Medallion pipeline on 2 million events · [video](https://www.youtube.com/watch?v=i47h763baNs)

# Part 2 · Interview prep

## Round 1: Databricks and Delta Lake
- Auto Loader · [video](https://www.youtube.com/watch?v=bN-azpnJNWs)
- Someone deleted your Delta table's files · [video](https://www.youtube.com/watch?v=Jv5v7WjsESU)
- Medallion architecture · [video](https://www.youtube.com/watch?v=zHRKDrmalPU)
- Partitioning vs Z-order vs liquid clustering · [video](https://www.youtube.com/watch?v=AJIWe0is5M0)
- SCD Type 2 with MERGE · [video](https://www.youtube.com/watch?v=oU9zuPwB4ZA)
- Dimensional modelling for gold · [video](https://www.youtube.com/watch?v=EgoXRKk_nR8)

## Round 2: Spark performance
- Driver vs executor OOM · [video](https://www.youtube.com/watch?v=-MxvK8pK9wI)
- Skew, spill and AQE · [video](https://www.youtube.com/watch?v=4pCCuuj3WPI)
- A 20-minute pipeline now takes 2 hours · [video](https://www.youtube.com/watch?v=jynarp6bXE4)
- Cut cost without missing the SLA · [video](https://www.youtube.com/watch?v=ONqQAyYP6wM)

## Round 3: Pipelines in production
- Lose the checkpoint, get duplicates · [video](https://www.youtube.com/watch?v=9Ob5KNyAv5g)
- Lakeflow Declarative Pipelines and data quality · [video](https://www.youtube.com/watch?v=wRVtyPkfLoc)
- Lakeflow Jobs · [video](https://www.youtube.com/watch?v=UMdX_aXRUq4)
- ADF: 100 tables, one pipeline · [video](https://www.youtube.com/watch?v=Xd6UutpGIZc)
- ADF integration runtime security · [video](https://www.youtube.com/watch?v=V76f3UspsQE)
- Incremental loads and CDC · [video](https://www.youtube.com/watch?v=6DNJWZvmIuM)
- CI/CD with Asset Bundles · [video](https://www.youtube.com/watch?v=FK0G6r_Q0EA)
- Disaster recovery · [video](https://www.youtube.com/watch?v=e2G7KHiHY1k)
- Production support: revenue 30x too high · [video](https://www.youtube.com/watch?v=QnoGzR3JX6E)
- 2 AM: the pipeline is down · [video](https://www.youtube.com/watch?v=SSShWkTGelc)

## Round 4: Governance, architecture and AI
- Unity Catalog · [video](https://www.youtube.com/watch?v=TDST2N3FU3w)
- PII masking · [video](https://www.youtube.com/watch?v=a60IlN7GE9M)
- Fabric vs Databricks vs Synapse · [video](https://www.youtube.com/watch?v=MJVYe5-SY9s)
- GenAI for data engineers · [video](https://www.youtube.com/watch?v=83s1uxbWj78)
- System design and leadership · [video](https://www.youtube.com/watch?v=zzZJgQL843U)

## Coming next
- Hands-on projects 1 to 10 from [projects.md](projects.md)
- Model serving and Databricks SQL dashboards
