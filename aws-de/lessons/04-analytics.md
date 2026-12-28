# Section 4: Analytics

## 4.1 Amazon Athena
Athena runs SQL on files in S3. There's no server and nothing to load. If the table is in the catalog, you can query it.

You pay for the data each query reads. The commonly listed price is five dollars per terabyte, with a minimum of ten megabytes per query. Prices differ by Region, so check the price page.

That makes cost easy to understand. Read less, pay less. And reading less is also faster. For once, cheap and fast are the same thing.

One: use Parquet, not CSV.

Two: filter on the partition column.

Three: name your columns. `SELECT *` reads all of them.

Four: `LIMIT 10` often doesn't save you. On many queries, Athena still reads far more than ten rows.

Use **workgroups**. A workgroup is a set of settings for a team. You can set a limit on how much one query may read. If somebody writes a bad query, it stops, and the bill doesn't grow.

Athena can also write. `CREATE TABLE AS SELECT` turns a CSV table into Parquet with one statement. And it can run MERGE on Iceberg tables.

A trap: many small files. A million files of ten kilobytes is slow in every engine. Compact them.

### Lab 8: the same answer for 0.34% of the bytes
**Ticket:** "The Athena bill went up. Same dashboard, same question."

We store the same rows in two ways, then ask the same question four times.

CSV with no filter reads 937,578 bytes. CSV for one day: 64,352. Parquet without a filter: 45,437. Parquet for one day: 3,232.

That's about 290 times less, and the answer is identical.

An honest note: our table is tiny. On real Athena, every one of these queries would be charged the ten-megabyte minimum. So the last column in the lab shows what the same shares would mean for a one-terabyte table: five dollars, or less than two cents.

On real AWS: look at "Data scanned" under each query. Make it a habit.

**Interview question:** Name three ways to cut an Athena bill without changing the answer.

## 4.2 Amazon Redshift
Athena is great when people ask questions now and then. **Redshift** is a data warehouse. It's made for many users, big joins and dashboards that must be fast all day.

**Serverless or provisioned?** With Serverless you don't choose machines. You pay for the compute you use, measured in RPU-hours, by the second, with a minimum of sixty seconds. When nobody runs a query, you pay only for storage. It's a good place to start. A small query every minute, all day, removes that benefit, because the warehouse never rests. Provisioned clusters are for steady, heavy use.

On your practice account, set a usage limit, and delete the workgroup and namespace when you finish.

**How data is spread.** Redshift divides each table across many slices. The **distribution style** decides where each row goes.

If two big tables are joined on parcel ID, and both are distributed by parcel ID, matching rows are already together. No data moves. That's the `KEY` style.

A small table, such as depots, can be copied everywhere. That's `ALL`.

If you don't know, use `AUTO`. Redshift watches your queries and chooses.

The **sort key** decides the order on disk. Sort by date, and a query for one week skips the rest.

**Loading.** Use `COPY` from S3. It loads many files in parallel. Never load a million rows with single INSERT statements.

`COPY` can also run automatically when new files land. And zero-ETL integrations can copy tables from databases such as Aurora without a pipeline of your own.

**Spectrum** lets Redshift read tables that stay in S3, through the Glue catalog. So keep years of history in the lake, and only the data people use every day in the warehouse.

Athena or Redshift? A few people and open questions: Athena. Many people, fast dashboards, complicated joins: Redshift. Many companies use both on the same Iceberg tables.

**Interview question:** What happens when you join two large tables that are distributed on different keys?

## 4.3 Star schema and history
A business user doesn't want forty tables. A **star schema** has one **fact** table in the middle. Each row is something that happened: a parcel was delivered. Around it are the **dimensions**: who, where, when. Customer, depot, date.

Facts have numbers you can add. Dimensions have words you filter by.

First, always write down the **grain**: what does one row mean? "One row per delivered parcel." If you can't say it in one sentence, stop and talk to the business. Most double counting starts here.

Now the hard part: dimensions change. Amira lives in London and moves to Leeds on the eighth of December.

**Type 1**: replace London with Leeds. It's simple. But last month's London revenue now moves to Leeds. The past has changed.

**Type 2**: keep both rows. The first is valid from the start until the eighth. The second is valid from the eighth. Each has its own **surrogate key**, a number we create ourselves.

When we load a parcel, we find the customer row that was true on that day.

Look at the condition: the parcel's date is on or after valid-from, and **before** valid-to. Not "before or on". If you use BETWEEN, a parcel on the day of the move matches both rows, and you count it twice.

Do you need type 2 for everything? No. Fix a spelling mistake with type 1. Keep history when somebody will ask, "What was true then?"

### Lab 9: the £1,031.63 mistake
**Ticket:** "London's revenue for last month changed after some customers moved house."

Forty customers move from London to Leeds. The dimension grows from 1,500 rows to 1,540. We run it again: still 1,540, and no customer has two current rows.

We build the fact table. It has 10,521 rows, exactly the number of delivered parcels. Nothing lost, nothing doubled.

Now compare. With history, London earned £26,356.96. With today's city, £25,325.33. The difference is £1,031.63.

Nobody stole it. A join moved it.

This is the number from the first minute of the course. Now you know how it happened.

On real AWS: run `sql/redshift_star.sql` in Redshift. The lab uses DuckDB in its place.

**Interview question:** How do you join a fact to a type 2 dimension without duplicating rows?
