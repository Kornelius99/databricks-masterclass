# Databricks Masterclass

Free, project-based course from zero to Databricks data engineer, taught on the **Lakehouse Lab** YouTube channel.
**10 prerequisites + 30 core lessons + 10 end-to-end projects**, with Azure, AWS and GCP covered equally.

Every query and every line of code in the videos runs for real, and the same code is in this repo.
The tests in `tests/` re-run each lesson on Apache Spark and check that the results still match what the video says.

## Data Engineering Full Course (11 hours)
Code for every section of the **[Data Engineering Full Course](https://youtu.be/UwqtiYabRr0)**, with a laptop setup guide for Windows, macOS and Linux:
**[de-full-course/](de-full-course)** · hands-on labs: [full-course-labs/](full-course-labs) · practice data: [datasets/shopflow](datasets/shopflow)

## AWS Data Engineering course (16 labs)
Build one project on AWS services and fix what breaks: S3, IAM, Lambda, Glue, Spark, Iceberg, Athena, Redshift, Kinesis and Step Functions.
Lessons and labs, no AWS account needed: **[aws-de/](aws-de)**

## Start here
1. Set up a free place to run the code: [docs/setup.md](docs/setup.md) (Databricks Free Edition, or local Spark).
2. Watch a lesson, then open its folder below and run the files in order.
3. Do the homework before watching the next lesson. Answers come with the next lesson.

## Course map
| Part | What | Status |
|---|---|---|
| Prerequisites | P01 to P10: SQL, Python, data modelling, ETL, big data, cloud, Git, file formats | P01 available |
| Core masterclass | Days 1 to 30: Spark, Delta Lake, pipelines, Unity Catalog, streaming, clouds, AI, architecture | D01 to D03 available |
| Projects | 10 end-to-end builds, beginner to architect | **All 10 built**, 157 acceptance tests |

Want it all in one video? Watch the **[full course on YouTube](https://www.youtube.com/watch?v=7xb9Ll8W7KU)** (5 hours) and follow along with the [course map](docs/full-course.md).

Full plan: [docs/curriculum.md](docs/curriculum.md) · Projects: [docs/projects.md](docs/projects.md) · Skills by job level: [docs/skills-matrix.md](docs/skills-matrix.md)

## Projects
Ten job-ready builds with synthetic data that has real problems planted in it, and tests that prove each problem is caught.
Each has a README with real results, a data dictionary, a deploy bundle and an `INTERVIEW.md` with the story, CV bullets and likely questions.

| # | Project | Level |
|---|---|---|
| P01 | [Retail sales lakehouse](projects/P01-retail-sales-lakehouse) | Beginner |
| P02 | [Telecom commission platform](projects/P02-telecom-commission-platform) | Beginner → intermediate |
| P03 | [Banking transactions: balances, alerts, reconciliation](projects/P03-banking-transactions-monitoring) | Intermediate |
| P04 | [Real-time e-commerce (Structured Streaming)](projects/P04-realtime-ecommerce-streaming) | Intermediate |
| P05 | [Healthcare PII standardisation](projects/P05-healthcare-pii-standardisation) | Intermediate → advanced |
| P06 | [Legacy warehouse migration](projects/P06-legacy-warehouse-migration) | Advanced |
| P07 | [Multi-cloud lakehouse: Terraform, bundles, DR](projects/P07-multicloud-lakehouse) | Architect |
| P08 | [Governance and compliance as code](projects/P08-governance-compliance) | Senior / lead |
| P09 | [Churn prediction with MLflow](projects/P09-churn-prediction) | Advanced AI |
| P10 | [AI data assistant: semantic layer and guardrails](projects/P10-ai-data-assistant) | Advanced AI |

Details and headline results: [docs/projects.md](docs/projects.md).

## Lessons
| # | Lesson | Video | Files |
|---|---|---|---|
| P01 | SQL foundations for data engineers | _link added on release_ | [prerequisites/P01-sql-foundations](prerequisites/P01-sql-foundations) |
| D01 | The Databricks platform, explained | in the [full course](docs/full-course.md) | [part1-learn/M04-databricks-platform/D01-platform](part1-learn/M04-databricks-platform/D01-platform) |
| D02 | One lakehouse on Azure, AWS and GCP | in the [full course](docs/full-course.md) | [part1-learn/M04-databricks-platform/D02-three-clouds](part1-learn/M04-databricks-platform/D02-three-clouds) |
| D03 | MLflow for data engineers | in the [full course](docs/full-course.md) | [part1-learn/M07-security-and-mlflow/D03-mlflow](part1-learn/M07-security-and-mlflow/D03-mlflow) |

## Each lesson folder contains
- `README.md`: notes, key ideas, the traps, interview questions and homework
- `01_setup.sql`: creates the tables and loads the sample data
- `02_lesson.sql`: every query from the video, in order
- `notebook.py`: the same lesson as a Databricks notebook (Workspace > Import)

The D lessons in `part1-learn/` mix SQL and Python, so each has one `lesson.py` instead: run it with
`python lesson.py`, or paste it into a Databricks notebook (delete the local Spark block; `spark` already exists there).

## Run the checks locally
```bash
pip install -r requirements-ml.txt   # or requirements.txt to skip the MLflow lesson
pytest -q tests
```
Needs Java 17 or newer, because PySpark runs on the JVM.

## Practice datasets

- [ShopFlow](datasets/shopflow/): the e-commerce database from the 5-hour SQL Full Course.
  One script builds it, so you get the same data as the video. Also available as [CSV files](datasets/shopflow/csv/).

## Hands-on labs for the Data Engineering Full Course

- [full-course-labs](full-course-labs/): 18 live-code labs on ShopFlow (SQL, Python, PySpark, Delta Lake, streaming, PII, medallion, SCD2, CDC, star schema, testing, incidents, interview drill).

## Databricks for Data Engineering: run the labs in Databricks

[`databricks-course/`](databricks-course/) holds the RideFlow data generator (`rf.py`) and the steps to follow every lab of the Databricks course in Databricks Free Edition: a Git folder, a notebook on serverless compute, and a Unity Catalog volume for files.

## Licence
MIT. Use it, share it, teach with it.
