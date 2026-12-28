# AWS Data Engineering: Full Course with 16 Labs (Lakehouse Lab)

Build one real project from start to finish: **ParcelFlow**, a fictional UK parcel delivery company.
You go from an empty S3 bucket to a reconciled gold table, then fix the things that break in production.

## How the labs run (honest)
- **No AWS account and no card needed.** The labs use the normal `boto3` SDK against [moto](https://github.com/getmoto/moto), an open-source AWS emulator that runs on your laptop.
- **Really running:** S3, IAM checks, DynamoDB, SQS, Kinesis, Glue Data Catalog, Step Functions, Secrets Manager, CloudFormation (all in the emulator), Spark 4.1 and Apache Iceberg.
- **Stand-ins:** DuckDB plays Athena and Redshift, SQLite plays the RDS source database, and the Lambda function is called directly. Each lab says so.
- **Not run here:** `sql/redshift_star.sql` needs a real Redshift. `infra/glue_job.yaml` is lint-checked but not deployed.
- An emulator is not AWS. It doesn't show real speed, limits, networking or cost, and it checks fewer permissions.
- All customers, emails and phone numbers are made up. The keys in `code/awsde.py` are dummy emulator values.

## Setup
You need Python 3.11+ and Java 17+ (Java is for labs 6 and 16).
```bash
python -m venv .venv
source .venv/bin/activate            # Windows: .venv\Scripts\activate
pip install -r requirements.txt
python code/setup_check.py
```
Run a lab: `python labs/lab01_s3_data_lake.py`. Run them all: `pytest -q tests`.

On Windows, Spark also needs `winutils`. The easiest way is to run labs 6 and 16 in WSL.

## The course
Each topic is a lesson, then a lab. Read them in order.
| Section | You learn | Labs |
|---|---|---|
| [0. Start](lessons/00-start.md) | What a data engineer does, setup | |
| [1. Foundations](lessons/01-foundations.md) | Accounts and cost, the service map, S3, IAM, networking | 1, 2 |
| [2. Bringing data in](lessons/02-ingestion.md) | Full, incremental and CDC loads, events, APIs | 3, 4 |
| [3. The lakehouse](lessons/03-lakehouse.md) | Glue Data Catalog, Spark, Glue jobs, Parquet and Iceberg | 5, 6, 7 |
| [4. Analytics](lessons/04-analytics.md) | Athena, Redshift, star schema and history | 8, 9 |
| [5. Streaming](lessons/05-streaming.md) | Kinesis, MSK, Firehose, Flink, late events | 10 |
| [6. Production](lessons/06-production.md) | Orchestration, security, quality, CI/CD, cost | 11 to 14 |
| [7. Job ready](lessons/07-job-ready.md) | Incidents, capstone, system design interview, exam and CV | 15, 16 |

## The labs
| # | Lab | AWS services | You fix or prove |
|---|---|---|---|
| 1 | S3 data lake | S3 | Recover a deleted file |
| 2 | Five IAM tickets | IAM, S3 | Five AccessDenied errors, with least privilege |
| 3 | Incremental load | RDS, DynamoDB, S3 | A crash that doesn't lose or repeat data |
| 4 | Event-driven loading | S3, SQS, Lambda | Repeated events, a bad file, a safe replay |
| 5 | Data catalog | Glue Data Catalog | Missing partitions and a new column |
| 6 | Glue Spark job | Glue 6, Spark 4.1 | Bronze to silver, with every row accounted for |
| 7 | Iceberg tables | S3, Glue, Iceberg | Upsert, time travel, schema change |
| 8 | Athena cost | Athena, Parquet | The same answer from about 0.3% of the bytes |
| 9 | Warehouse and SCD2 | Redshift | £1,031.63 of revenue in the wrong city |
| 10 | Streaming | Kinesis | A hot shard, duplicates, late events |
| 11 | Orchestration | Step Functions | Bad days are never published |
| 12 | Security and PII | KMS, Secrets Manager, S3 | A phone number hiding in a notes column |
| 13 | Data quality and alerts | CloudWatch | Five kinds of bad day |
| 14 | Infrastructure as code | CloudFormation | Dev and prod from one file |
| 15 | Six production incidents | All | Wrong number first, then the fix |
| 16 | Capstone | S3, Spark, Iceberg, Glue | Run twice, reconciled to the penny |

Tickets, hints and "do it on real AWS" steps: [LABS.md](LABS.md).

## Using a real AWS account
New customers can get up to $200 in credits on the Free plan, which ends after 6 months or when the credits run out ([AWS Free Tier](https://aws.amazon.com/free/)).
Before you create anything: turn on MFA for the root user, stop using root, and set a budget alert.
After each lab, delete what you made. Kinesis provisioned streams, Redshift and NAT gateways can cost money while idle.

Questions? Ask in the comments on the [Lakehouse Lab](https://www.youtube.com/@Lakehouse_Lab) YouTube channel.
