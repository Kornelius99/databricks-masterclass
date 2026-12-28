# Section 3: The lakehouse

## 3.1 The Glue Data Catalog
S3 holds files. It doesn't know what's inside them. Imagine a library with a million books and no catalogue. Everything is there, and nobody can find it.

The **Glue Data Catalog** is that catalogue. It stores databases and tables. A table here is only a description: the columns, their types, the file format, and the folder in S3. The data itself doesn't move. Drop a normal external table, and your files are still there.

Athena, Glue, EMR and Redshift can all read the same catalog. Describe the data once, and every engine sees the same table.

**Partitions.** Our files are in one folder per day. In the catalog, each of those folders is a partition. When you ask for one day, the engine reads one folder.

Choose a partition column that people filter by, and that has a small number of values. A date is usually right. A customer ID is usually wrong: a million customers means a million tiny folders.

New folder, no partition in the catalog? Then the query simply doesn't see it. No error. Just a smaller number.

There are four ways to keep it up to date.

One: your load job adds the partition itself. It's simple and exact, and it's my first choice.

Two: a **crawler** looks through S3 and works out the tables. It's handy for exploring, but it guesses types, and it costs money each time.

Three: `MSCK REPAIR TABLE` in Athena scans all the folders. It gets slow when there are many.

Four: **partition projection**. You tell Athena the pattern, such as one folder per day, and it calculates the list.

And with Iceberg tables, this problem goes away. We'll see why in 3.4.

**Schema drift** means the source changed its columns. It will happen. A new column at the end is usually harmless. A renamed column, a changed type or a new column in the middle can break things, or worse, put wrong values in the right place.

### Lab 5: two missing days
**Ticket:** "The report is missing two days, but I can see the files."

The catalog knows twelve partitions. S3 has fourteen folders.

We add the two partitions, and the table returns 11,242 rows.

Then we ask for one day and check how much was read: one partition, 799 rows.

Last, the source added a column called `service_level` on the tenth of December. We compare the files with the catalog, find the new column, and add it on purpose. We don't let it slip in quietly.

On real AWS: Athena, `SHOW PARTITIONS`, then `ALTER TABLE ADD PARTITION`.

**Interview question:** Your colleague says the data is in S3 but the query returns nothing. What do you check first?

## 3.2 Spark basics
You need to count a million coins. Alone, it takes all week. So you call a hundred friends, give each one a bag, and add up their answers. That's Spark.

The **driver** is the organiser. It makes the plan. The **executors** are the friends. They do the work. A bag is a **partition**. One friend counting one bag is a **task**.

Some work is easy to share. "Remove every coin that's damaged." Each friend can do that alone. Spark calls this a narrow transformation.

Some work isn't. "Put all the pound coins together, all the two-pound coins together." Now friends must swap coins with each other. This is a **shuffle**. Data moves over the network, and it's usually the slowest part of a job. Joins, group by, distinct and window functions usually cause one.

**Lazy** is the second idea. When you write filter or join, Spark does nothing. It only writes down the plan. It starts when you ask for a result, such as a count or a write. That lets it improve the plan first. It also means that an error may appear ten lines after the line that caused it.

**Skew** is the third. A hundred friends, but one of them got a bag with half the coins. Ninety-nine finish in a minute and wait an hour. In the Spark UI you see one task that takes much longer than the others.

What can you do? Let Adaptive Query Execution split the big partitions in a join. It's on by default. If one of the tables is small, **broadcast** it: send every friend a full copy, so nobody has to swap. If one key is still too big, add a random number to the key. That's called **salting**, and you'll do it in lab 15.

**Memory.** Never call `collect()` on a big table. It brings every coin back to the organiser's desk, and the desk breaks.

Use the DataFrame API or SQL. They produce the same plan. Avoid plain Python functions on each row, called UDFs. Built-in functions are nearly always faster, because Spark can understand and optimise them.

**Interview question:** Your job has 200 tasks. 199 finish in 20 seconds. One takes 40 minutes. What is happening, and what are three possible fixes?

## 3.3 AWS Glue
Glue runs Spark for you. There are no servers to set up. You give it a script and choose how many workers you want. You pay for the time the job runs.

Glue 6 uses Spark 4.1 and Python 3.13. Older versions stop being supported: Glue 0.9, 1.0 and 2.0 reached their end on the first of April 2026. When you join a new company, check the Glue version of every job. It's an easy way to help in your first week.

One change to know in Glue 6: the older S3 connector called EMRFS is gone. It uses the open-source one, S3A. If an old job sets EMRFS options, clean them up before you upgrade.

**Workers.** A G.1X worker has 4 virtual CPUs and 16 gigabytes of memory, and it counts as one DPU. G.2X is double. Start small: two G.1X workers are enough for our project. Turn on auto scaling for bigger jobs, set a timeout, and check the job metrics before you add more. The default timeout is long, so a stuck job can run for hours and you pay for all of it.

**Job bookmarks** remember which files were already processed. They're useful for simple file loads. But they hide the state from you, and going back to reload a day can be confusing. In this course we use our own control table or replace whole days, because you can see what happens.

**Glue or EMR or Lambda?**

Small file, a few seconds: Lambda.

Spark, and you don't want to run servers: Glue, or EMR Serverless.

Special settings, other frameworks such as Trino, or very large steady work where you want to tune every detail: EMR.

Just SQL on tables that already exist: maybe you don't need Spark at all. Use Athena.

Let me show you how I write a job. There are three parts.

Read: with a schema that I wrote myself. I don't let Spark guess, because a guess can change tomorrow.

Transform: one function that takes a DataFrame and gives back two, good rows and bad rows. There's no reading or writing inside, so I can test it on my laptop in seconds.

Write: replace only the days in this run. That's `partitionOverwriteMode dynamic`. Without that setting, overwrite deletes **every** day in the table. People have learned this in production. Learn it here.

### Lab 6: account for every row
**Ticket:** "Clean the parcels. I want to know what happened to every row."

We start with 11,242 rows. Some are duplicates, because one export was sent twice. Six have no depot. Six have a price of zero or less.

Run the job. Silver has 11,190. Quarantine has 12. That's 11,202. Forty rows are missing. Where are they?

They are the duplicates. 11,190 plus 12 plus 40 is 11,242. Every row has an explanation.

This is called **reconciliation**, and it's the habit that makes people trust you.

Now run it again. Same numbers. The job is idempotent.

On real AWS: upload the same script, choose Glue 6.0 and two G.1X workers, and add the three job parameters.

**Interview question:** Why keep bad rows instead of dropping them?

## 3.4 Parquet and Iceberg
A CSV file stores one row after another. To add up the prices, the computer must read every name, address and date as well.

**Parquet** stores one column after another. To add up the prices, it reads only the prices. Values in one column look alike, so they compress well. And Parquet keeps the smallest and largest value of each block, so the engine can skip blocks that can't match.

But Parquet files have a problem. You can't change one row. You must rewrite the file. And if a job fails halfway, readers may see half the files. And two jobs writing together can damage each other's work.

**Apache Iceberg** solves this. It's a table format: a layer of small files that says exactly which data files belong to the table right now.

Think of a restaurant menu. The kitchen can prepare new dishes all day. Guests only see them when the new menu is printed. In Iceberg, each change prints a new menu. It's called a **snapshot**.

What does that give us?

All or nothing: readers see the old version or the new one, never half.

MERGE, UPDATE and DELETE on files in S3.

Time travel: read the table as it was yesterday.

Safe schema changes: add or rename a column without rewriting files.

And hidden partitions: you filter on the timestamp, and Iceberg finds the right files itself. You don't add partitions to the catalog any more.

It isn't free. Iceberg tables need housekeeping. Small files must be joined together: that's **compaction**. Old snapshots must be **expired**, or you pay to store every old version. And files that no snapshot uses must be removed.

You can do that with Athena, using `OPTIMIZE` and `VACUUM`. The Glue catalog can do it for you with table optimisers. Or you can use **Amazon S3 Tables**, a type of bucket made for Iceberg, which does this housekeeping automatically.

**A privacy point.** You delete a customer's row, but an old snapshot still has it. The data isn't really gone until that snapshot is expired. Remember this when somebody asks for their data to be erased.

What about Delta Lake? It's the same idea, and it's very common with Databricks. On AWS, Iceberg has the widest support across services. If you know one, you can learn the other in a day.

### Lab 7: change rows in a file-based table
We load 1,000 parcels. Then a batch arrives with 50 returned parcels and 200 new ones. One upsert: 50 updated, 200 inserted. The table now has 1,200 rows.

Run the same batch again. Zero updated, zero inserted. A retry is harmless.

Then we travel back. Before the batch, no parcels were returned. Now, fifty.

Finally we add a column. The 1,200 old rows show null, and the new rows have a value. No old file was rewritten.

**Interview question:** What does Iceberg add to plain Parquet files, and what extra work does it bring?
