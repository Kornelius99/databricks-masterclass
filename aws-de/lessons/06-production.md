# Section 6: Running it in production

## 6.1 Orchestration
You have five jobs. Clean the parcels, then build the facts, then check, then publish. You could start each one with a timer: one o'clock, two o'clock, three o'clock. One night the first job takes ninety minutes. The second starts on half the data. Every job is green, and the report is wrong.

An **orchestrator** starts a step when the one before it has succeeded. It retries, it stops, and it calls for help.

**Step Functions** is AWS's own. You draw a state machine: tasks, choices, retries. There's nothing to keep running, and it connects directly to other AWS services.

**Amazon MWAA** is managed Apache Airflow. You write workflows in Python. It suits many pipelines with many dependencies, backfills, and teams that already know Airflow. A normal MWAA environment costs money all day, even when nothing runs. There's also MWAA Serverless, where you pay for the time your tasks run.

**EventBridge Scheduler** starts things at a time. **Glue workflows** can join Glue jobs together.

A simple rule: mostly AWS services and a few pipelines, Step Functions. Dozens of pipelines and a Python team, Airflow.

Three details separate a demo from production.

One: **retry with backoff**, and only for errors that can go away. A network error can. A missing column can't.

Two: **pass the date in**. Never write "today" inside a job. If the job takes a date, you can run last Tuesday again. If it uses today, you can't.

Three: **every step is safe to repeat**. Without that, retries make things worse.

### Lab 11: never publish a bad day
**Ticket:** "A wrong number reached the CEO. Never publish a day that doesn't reconcile."

The machine reads the result for the day. If it says RECONCILED, it publishes. If not, it sends an alert and fails.

We test three days. The twelfth is good: published. On the thirteenth the numbers don't match: not published, alert sent. On the fourteenth the load never ran at all: not published, alert sent.

Look at the third case. Many pipelines forget it. No result is not a good result.

**Interview question:** Would you choose Step Functions or Airflow, and why?

## 6.2 Security and personal data
A name, an email, a phone number, an address. This is personal data, or PII. Collect only what you need, protect it, and know where it is.

**Encryption.** S3 encrypts new objects by default. For sensitive data, use your own key in **KMS**. Then reading needs two permissions: the file and the key. Block the key, and nobody can read the data. KMS charges per request, so turn on S3 Bucket Keys, which cut the number of calls.

In transit, refuse plain HTTP with a bucket policy.

**Secrets.** Database passwords go in **Secrets Manager**. The job asks for them when it runs. If a password is in your code, it's in your Git history, even after you delete it. Change the password; don't just delete the line.

**Who sees what.** IAM works with files and folders. **Lake Formation** works with tables, columns and rows. "Analysts may see orders, but not the email column." "The Leeds team sees only Leeds." One set of rules for Athena, Glue and Redshift.

**Hiding identity.** Analysts want to count customers. They don't need to know who they are. So replace the email with a token.

A plain hash is not enough. Emails are easy to guess. I can hash a million likely emails and compare. Use a **keyed** hash, and keep the key in Secrets Manager. Without the key, guessing doesn't help.

This is pseudonymised data. Under UK GDPR it's still personal data while somebody can link it back. Don't call it anonymous.

I'm an engineer, not a lawyer. In your company, ask the data protection team.

### Lab 12: the phone number in the notes
**Ticket:** "Analysts need to count customers without seeing emails."

We replace 1,500 emails with 1,500 different tokens. The same person always gets the same token, so joins still work. We hash a guessed email in the plain way, and it doesn't match.

Then we add a gate before publishing. It looks for things that look like emails and phone numbers. The raw table is blocked. The clean table passes.

Now somebody adds a harmless column called notes. The gate blocks it. A courier wrote, "Call me on this number."

Personal data hides in free text. Check values, not only column names.

On real AWS: Amazon Macie can look for personal data in S3 for you.

**Interview question:** A customer asks you to delete their data. Which places in this platform must you check? Think about bronze files, old S3 versions, Iceberg snapshots and the warehouse.

## 6.3 Data quality and alerts
The job was green, but the file was empty. Green means the code didn't crash. It says nothing about the data.

You need two kinds of checks. **Is the pipeline healthy?** Did it run, and how long did it take? **Is the data healthy?** Start with five questions.

Is it **there**: did we get about as many rows as usual?

Is it **fresh**: how old is the newest row?

Is it **unique**: any repeated keys?

Is it **valid**: prices above zero, a known depot?

Does it **agree** with the source: same count, same total?

What should happen when a check fails? Decide before the night it happens. A missing price: move the row to quarantine and continue. An empty file: stop, and keep yesterday's report. A little fewer rows than usual: continue, but tell someone.

**Alerts people read.** If you send fifty alerts a day, people read none of them. Every alert needs an owner, a reason and a first step. "Parcels for 14 December: 0 rows, normally about 800. Yesterday's report is still live. First step: check the export in the landing folder."

On AWS, **Glue Data Quality** runs rules on your tables. **CloudWatch** stores the metrics and raises alarms, and **SNS** sends them to email or chat.

One setting matters more than people think: treat missing data as bad. If the check itself doesn't run, you want to know.

### Lab 13: five kinds of bad day
We use the same rules on five days. The good day passes. The empty file fails. The file sent twice fails on duplicates. Yesterday's file sent again fails on its dates. Half a file fails on row count and freshness.

One set of rules catches all four problems. And the alarm also rings when no number arrives.

**Interview question:** You can add only three checks to a pipeline. Which three, and why?

## 6.4 Infrastructure as code and CI/CD
You built everything by clicking. It works. Now build it again for production, exactly the same. Which boxes did you tick?

**Infrastructure as code** means you write down what you want in a file, and the tool builds it. The file is in Git. You can review it, repeat it and go back.

On AWS you'll see three. **CloudFormation**: built in, YAML files. **CDK**: you write Python or TypeScript, and it makes CloudFormation. **Terraform**: works with many clouds, and it's very common in job adverts. The idea is the same. Our lab uses CloudFormation. Terraform isn't in our labs, so learn it next if your job adverts ask for it.

Look at three things. **Parameters**: the environment is dev or prod, and one file builds both. **Outputs**: names that other stacks can use. And **DeletionPolicy: Retain** on the bucket. If someone deletes the stack, the data stays. Always protect what you can't rebuild.

Before you change production, create a **change set**. It shows what will be added, changed or replaced. "Replaced" is the dangerous word: it can mean deleted and made again.

**CI/CD.** You open a pull request. GitHub Actions runs the tests and checks the template. A person reviews it. After the merge, it goes to dev, then to prod with an approval.

How does GitHub sign in to AWS? Not with saved keys. Use **OIDC**: GitHub proves who it is and gets a role for a short time. There's nothing to leak. Limit the role to your repository and branch.

### Lab 14: dev and prod from one file
We check the template with cfn-lint: no problems. We deploy dev, and then prod, from the same file. Dev has one Kinesis shard, and prod has four. Everything else has the same shape.

Remember the honest note: the emulator doesn't apply the bucket's versioning setting from a template. AWS does. Check it there.

**Interview question:** Somebody changed production by hand. How do you find out, and what do you do next? (Look up drift detection.)

## 6.5 Cost: where the money goes
Good engineers know what their pipelines cost. Open Cost Explorer once a week, and group by service and by tag.

Five quick wins.

One: **stop what's idle**. Development clusters at night, empty streams, old endpoints.

Two: **read less**. Parquet, partitions, fewer columns.

Three: **set limits**. Glue timeouts, Athena workgroup limits, Redshift usage limits.

Four: **clean storage**. Lifecycle rules for old versions, and expire Iceberg snapshots. Also remove unfinished multipart uploads: you pay for them and can't see them in the normal list.

Five: **look at the network**. S3 traffic through a NAT gateway should use a gateway endpoint.

And the biggest one isn't technical: ask whether anybody still uses the table. The cheapest pipeline is the one you turned off.

**Pause and try:** choose one job in our project. What makes its cost go up when the data grows ten times? What could you change first?
