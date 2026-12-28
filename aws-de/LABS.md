# Lab guide

**How to use it:** read the ticket, decide what you would do, then run the lab and read the code. For real practice, delete the fix from the file and write it yourself: the checks will tell you when it works.

## Lab 1: S3 data lake
**Ticket:** "Set up storage for parcel exports. Last month someone deleted a day and we lost it."
**Think about:** What does a delete do in a versioned bucket? Why one folder per day?
**On real AWS:** S3 → Create bucket → enable Versioning → Management → Lifecycle rules.
**Interview question:** How do you recover a deleted object, and when can't you?

## Lab 2: five IAM tickets
**Ticket:** five colleagues get AccessDenied. Give each one only what they need. Payroll must stay closed.
**Hint:** `ListBucket` works on the bucket ARN. `GetObject` works on the objects ARN (`/*`). An explicit Deny always wins.
**On real AWS:** IAM → Policy simulator. CloudTrail shows the failing action (S3 object calls need data events turned on).
**Interview question:** A user has Allow and still gets denied. Name four places you would look.

## Lab 3: incremental load
**Ticket:** "The full load takes three hours. Load only changes, and don't break when the network drops."
**Hint:** When should the watermark move: before or after the write?
**On real AWS:** RDS → Glue JDBC job or AWS DMS → S3, with the watermark in DynamoDB.
**Interview question:** What does a watermark miss? (Hard deletes and late commits. See incident 2 in lab 15.)

## Lab 4: event-driven loading
**Ticket:** "Load each file when it lands. One bad file must not block the others."
**Hint:** Events can arrive twice. A replayed event describes the old version of the file.
**On real AWS:** S3 → Event notifications → SQS → Lambda trigger → turn on "Report batch item failures".
**Interview question:** Why put SQS between S3 and Lambda?

## Lab 5: Glue Data Catalog
**Ticket:** "The report is missing two days, but I can see the files."
**Hint:** Athena reads what the catalog knows, not what the bucket holds.
**On real AWS:** Athena → `ALTER TABLE ... ADD PARTITION`, `MSCK REPAIR TABLE`, a crawler, or partition projection.
**Interview question:** Crawler, partition projection or Iceberg: when would you use each?

## Lab 6: Glue Spark job
**Ticket:** "Clean the parcels. I want to know what happened to every row."
**Hint:** source = silver + quarantine + duplicates.
**On real AWS:** upload `glue/silver_parcels_job.py` → Glue → ETL jobs → Script editor → Glue 6.0 → 2 × G.1X → add the job parameters.
**Interview question:** Why send bad rows to quarantine instead of dropping them?

## Lab 7: Iceberg
**Ticket:** "Update 50 parcels, add 200, and show me yesterday's version."
**On real AWS:** Athena: `CREATE TABLE ... TBLPROPERTIES ('table_type'='ICEBERG')`, then `MERGE INTO`.
**Interview question:** What does Iceberg add to plain Parquet files?

## Lab 8: Athena cost
**Ticket:** "The Athena bill went up. Same dashboard, same question."
**Hint:** You pay for bytes read, with a 10 MB minimum per query. Compare file format, columns and partitions.
**On real AWS:** every query shows "Data scanned". Set a limit per workgroup.
**Interview question:** Three ways to cut an Athena bill without changing the answer?

## Lab 9: warehouse and SCD2
**Ticket:** "London's revenue for last month changed after some customers moved house."
**On real AWS:** run `sql/redshift_star.sql` in a Redshift Serverless workgroup.
**Interview question:** How do you join a fact to an SCD2 dimension without duplicating rows?

## Lab 10: Kinesis
**Ticket:** "One shard is throttled, and hourly counts are too low."
**Hint:** Look at how many different partition keys there are. Compare event time with arrival time.
**On real AWS:** CloudWatch → `WriteProvisionedThroughputExceeded` and `GetRecords.IteratorAgeMilliseconds`.
**Interview question:** How do you choose a partition key?

## Lab 11: Step Functions
**Ticket:** "A wrong number reached the CEO. Never publish a day that doesn't reconcile."
**On real AWS:** Step Functions → Create → paste `infra/daily_pipeline.asl.json`.
**Interview question:** Step Functions or Airflow (MWAA)?

## Lab 12: security and PII
**Ticket:** "Analysts need to count customers without seeing emails."
**Hint:** Why isn't a plain hash enough? Because anyone can hash a list of guessed emails and compare.
**On real AWS:** KMS, Secrets Manager, and Lake Formation for column-level access.
**Interview question:** Is pseudonymised data still personal data under UK GDPR? (Yes, while someone can link it back.)

## Lab 13: quality and alerts
**Ticket:** "The pipeline was green, but the file was empty."
**On real AWS:** Glue Data Quality, CloudWatch alarms and SNS. Set missing data to count as bad.
**Interview question:** Which three checks would you add to a pipeline first?

## Lab 14: infrastructure as code
**Ticket:** "Prod was built by hand and nobody knows how."
**On real AWS:** `aws cloudformation deploy --template-file infra/platform.yaml --stack-name parcelflow-dev --capabilities CAPABILITY_IAM`
**Check on real AWS:** the bucket has versioning on. The emulator ignores that setting in a template.
**Careful:** the lake and control table are kept when you delete the stack. Delete them yourself after practice.
**Interview question:** Why keep the bucket when the stack is deleted?

## Lab 15: six incidents
Doubled revenue, missing late rows, a join that multiplies money, a moved column, a skewed Spark key, a timezone gap.
**Practise:** for each one, say what you would check first, how you would fix it, and how you would stop it happening again.

## Lab 16: capstone
Raw files in S3 → Spark silver → Iceberg gold in the Glue catalog. Run it twice: nothing changes, and gold matches billing to the penny.
**Portfolio task:** add a customer dimension from lab 9, a quality gate from lab 13, and your own README.
