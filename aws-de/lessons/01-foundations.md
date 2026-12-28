# Section 1: AWS foundations

## 1.1 Accounts, Regions and not getting a surprise bill
AWS is a very large set of computers that you rent by the second. A **Region** is a place in the world, such as London, which AWS calls eu-west-2. Inside a Region there are **Availability Zones**. Each zone is one or more separate data centres with their own power. If one zone has a problem, the others keep going.

How do you choose a Region? Four questions. Where is the law asking you to keep the data? Where are your users and source systems? Does the Region have the services you need? And what does it cost, because prices are different in each Region.

Keep your data and your compute in the same Region. Moving data between Regions is slower, and you pay for it.

An **account** is a box around everything you own in AWS. Companies use many accounts: one for development, one for production, one for security logs. If somebody makes a mistake in dev, prod is safe.

Now the part most courses skip: money. New customers can get up to two hundred dollars in credits on the Free plan. The plan ends after six months, or when the credits run out, whichever comes first.

On day one, do these four things.

One: turn on multi-factor authentication for the root user. Root can do anything, including closing the account.

Two: stop using root. Create a normal admin user through IAM Identity Center, and use that.

Three: create a budget with an email alert. Ten dollars is a good start.

Four: tag what you create. A tag is a label, like project equals parcelflow. Later you can ask, "What did this project cost?"

A budget alert is a smoke alarm, not a sprinkler. It tells you there's a fire. It doesn't put it out. So after every practice session, delete what you built.

The usual surprises are things that cost money while they do nothing: NAT gateways, provisioned Redshift clusters, and Kinesis streams with fixed shards.

**Interview question:** What is the difference between a Region and an Availability Zone, and which one protects you from a power failure in one building?

## 1.2 The data map: which service does what
AWS has more than two hundred services. A data engineer uses about fifteen of them often. Let's put them on one map.

**Store.** Amazon S3 stores files. It's the centre of everything. Amazon RDS runs normal databases such as PostgreSQL. DynamoDB is a key-value database: you give it a key and it returns one item, very fast.

**Bring data in.** AWS DMS copies databases and follows their changes. Kinesis takes in a stream of events. Amazon AppFlow copies data from SaaS apps such as Salesforce. Lambda runs a small piece of code when something happens.

**Describe.** The Glue Data Catalog remembers what tables you have, what columns they contain and where the files are.

**Transform.** Glue runs Spark without you managing servers. EMR also runs Spark, but gives you more control. Athena can transform with SQL.

**Serve.** Athena runs SQL directly on files in S3. Redshift is a data warehouse for many users and heavy dashboards. AWS Quick Sight draws the charts. It used to be called Amazon QuickSight, and you'll still see that name in many places.

**Run and protect.** Step Functions and Airflow run things in the right order. CloudWatch watches. IAM decides who can do what. KMS holds encryption keys. Lake Formation controls who sees which tables, rows and columns.

Here is our project. Files land in S3. Glue cleans them with Spark. The tables are in Iceberg format and listed in the Glue catalog. Athena and Redshift read them. Step Functions runs the whole thing every night.

Don't try to learn every service. Learn the jobs: store, ingest, describe, transform, serve, run. When AWS launches something new, ask, "Which of these six jobs does it do?"

Services also get old. In 2026 AWS closed Glue Ray jobs to new customers, and S3 Select has been closed to new customers since 2024. If you find a tutorial that uses them, look for a newer one. AWS lists these changes on its Lifecycle Changes page.

**Pause and try:** a shop wants to load new orders every hour from PostgreSQL and show a dashboard. Which services would you pick? Write it down, and check your answer again at the end of the course.

## 1.3 Amazon S3
S3 is where almost every AWS data project starts. It stores files. AWS calls them **objects**, and they live in **buckets**.

Here's the first surprise. S3 has no real folders. This file is called `landing/parcels/dt=2026-12-10/parcels.csv`. That whole thing is one long name, called a **key**. The console draws folders to help you.

So why do we care about the name? Because tools like Athena and Spark use it. If the date is in the name, they can skip thirteen days and read only one. In lab 8 you'll see how much money that saves.

A simple layout: `landing` for files as they arrive, `bronze` for the raw history, `silver` for clean data, `gold` for business tables, and `quarantine` for bad rows. Many companies use a separate bucket for each. That makes permissions easier.

Second: S3 is **strongly consistent**. After a write succeeds, the next read sees the new file. Old blog posts say you must wait. That hasn't been true since December 2020.

Third: **storage classes**. S3 Standard is for data you use often. Standard-IA costs less to store, but you pay to read. Glacier classes are for archives. If you don't know how often you'll read something, Intelligent-Tiering moves it for you, for a small monitoring fee.

Fourth: **file size**. A thousand tiny files are slower than one file of the same total size, because opening each file takes time. Aim for files of roughly 128 to 512 megabytes in big tables.

Three settings matter on day one.

One: block public access. Leave it on.

Two: versioning. When a file is deleted or replaced, S3 keeps the old one.

Three: lifecycle rules. Old files move to cheaper storage, and old versions are removed later. Without this, versioning quietly grows your bill.

**Common mistake:** putting customer names or emails in the file name. Names appear in logs and lists, even when the file itself is encrypted.

### Lab 1: the ticket
**Ticket:** "Set up storage for the parcel exports. Last month someone deleted a day, and we lost it."

We create the bucket, block public access and turn on versioning. Then we land fourteen files, one for each day.

Now somebody makes a mistake. The tenth of December is gone. We had fourteen files, and now we see thirteen.

Pause here. Is the data really gone?

It isn't. In a versioned bucket, a normal delete adds a small marker on top of the file. The file is still underneath. Remove the marker, and it's back.

Be careful, though. If someone deletes the version itself, it really is gone. So give very few people permission to delete versions.

On real AWS: open the bucket, turn on Show versions, select the delete marker, and delete it.

**Interview question:** How do you recover a deleted object in S3, and when can't you?

## 1.4 IAM: who can do what
IAM answers one question, millions of times a day: is this caller allowed to do this action on this thing?

Four words. A **user** is a person or program with long-term keys. A **role** is a set of permissions that somebody borrows for a short time. A **policy** is a JSON document that lists permissions. A **principal** is whoever is asking.

Use roles wherever you can. A Glue job uses a role. A Lambda function uses a role. People should sign in through Identity Center and get a role too. Long-term keys leak: they end up in code, in chat and on old laptops.

Read a policy like a sentence. **Effect**: allow or deny. **Action**: what, such as `s3:GetObject`. **Resource**: on which thing. **Condition**: only if something is true, for example only over HTTPS.

Now the most common mistake in data engineering on AWS. Listing a bucket is an action on the bucket. Reading a file is an action on the object. The bucket's ARN ends with the bucket name. The objects' ARN ends with slash star. Mix them up and you get Access Denied.

How does AWS decide? Everything starts as denied. If any policy says Deny, the answer is no, and nothing can change that. If there's no Deny and something says Allow, the answer is yes. Other limits can still block you: organisation policies, permission boundaries, the bucket policy, and the KMS key policy. If you can read the bucket but not an encrypted file, look at the key.

**Least privilege** means giving only what the job needs. The silver job reads bronze and writes silver. It doesn't need payroll. It doesn't need `s3:*`.

It feels slower on day one. On the day a key leaks, it's the difference between a small problem and the news.

### Lab 2: five tickets
Five colleagues get Access Denied. For each one, read the policy, guess the problem, then run the fix.

Ticket one: "I can list the bucket but not read files." Look at the resource on GetObject. It's the bucket, not the objects.

Ticket two is the same mistake the other way round.

Ticket three: the job reads but can't write. It never had PutObject. We add it for gold only.

Ticket four is my favourite. "I have Allow, so why am I denied?" There's a Deny on the whole silver folder. Deny wins. We make the Deny smaller, so it covers only payroll.

Ticket five: a job can't delete its temporary files. We add DeleteObject, only in the temp folder.

After every fix, the lab also checks that payroll is still closed. A fix that opens too much is not a fix.

On real AWS: use the IAM policy simulator, and look in CloudTrail for the action that failed. To see reads of single files there, turn on S3 data events.

**Interview question:** A user has Allow and still gets denied. Name four places you would look.

## 1.5 Networking for data engineers
You don't need to be a network engineer. You need to answer one question: why can't my job reach the database?

A **VPC** is your private network in AWS. It's divided into **subnets**. A public subnet has a route to the internet. A private subnet doesn't. Databases live in private subnets.

A **security group** is a guest list around a resource. It says who may connect, and on which port. PostgreSQL uses port 5432.

By default, a Glue job runs in AWS's network, not in yours. To reach a private database, you create a Glue **connection** with a subnet and a security group. Glue then puts a network card for the job inside your VPC.

Two things usually go wrong. First, the workers must be able to talk to each other, so the security group needs a rule that allows traffic from itself. Second, once the job is inside your private subnet, it may lose its path to S3.

The fix for S3 is a **gateway endpoint**. It's a private door from your VPC to S3. It has no hourly charge. Without it, people often add a NAT gateway, and send terabytes of data through it, paying for every gigabyte. Check this first when a data platform's network bill looks strange.

For other services, such as Secrets Manager, you use an **interface endpoint**. Those do cost money per hour.

When a connection times out, check in this order. Is the name found? Is there a route? Does the security group allow the port? Is the database listening? A **timeout** usually means the network. An **"access denied"** or **"password failed"** means you reached the other side, and the problem is permissions.

That one sentence will save you hours.

**Interview question:** A Glue job in a private subnet can read RDS but times out on S3. What's missing?
