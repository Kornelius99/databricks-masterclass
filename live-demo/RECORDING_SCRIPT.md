# Recording script: free demo class (Premiere, Saturday 2 January, 7 PM IST)

**Title:** Build Your First Databricks Pipeline: CSV → Delta Table (Free Demo Class)
**Length:** about 35–40 minutes
**Notebook:** `demo_csv_to_delta.py` (import it into Databricks: Workspace → Import → File)
**Files:** `data/orders_raw.csv` and `data/orders_day2.csv`

The numbers below come from running this exact notebook on these exact files (the files are fixed, so you'll see the same counts).
Only the timestamps (`ingested_at`, `DESCRIBE HISTORY`) will differ.

**Before you record**
- Sign in to Databricks Free Edition, import the notebook, and download the two CSV files to your laptop.
- Do one full dry run. Then drop the schema so you can start clean on camera:
  `DROP SCHEMA IF EXISTS workspace.shopflow_demo CASCADE`
- Zoom the browser to 125–150% so code is readable.
- Close notifications, email and chat.

---

## Part 1 · Hook and welcome (0:00–2:30)

> Welcome to Lakehouse Lab, this is Korneli.
>
> In the next 35 minutes you'll build a real data pipeline on Databricks, the same kind of thing data engineers build at work every day.
>
> We start with a messy CSV file: duplicates, missing values, wrong numbers, broken dates. And we finish with a clean, trusted Delta table that you can query with SQL, update every day, and even travel back in time on.
>
> Everything is free. You only need a free Databricks account, and the files are on my GitHub, link in the description.
>
> And stay till the end, because I'll tell you about my first live batch: a 4-week Databricks + PySpark Bootcamp.

**On screen:** the "What we'll build" cell (bronze → silver → MERGE → time travel).

## Part 2 · What a data engineer does (2:30–5:00)

> Quick picture before we code. Data arrives from apps, websites, stores, as files or streams. It's never clean.
> A data engineer's job is to land it, clean it, and make it trusted, so analysts, dashboards and AI can use it.
>
> On Databricks we do this in layers. **Bronze** is the raw data, exactly as it arrived. **Silver** is clean and typed. **Gold** is business-ready reports.
> Today we build bronze and silver, plus the daily update.

**On screen:** a simple bronze → silver → gold drawing, or just the markdown cell.

## Part 3 · Setup: schema and volume (5:00–9:00)

Run the setup cell.

> First, a home for our data. A **schema** holds our tables. A **volume** holds our files.
> In Free Edition the catalog is called `workspace`, so our schema is `workspace.shopflow_demo`.

Upload `orders_raw.csv`: **Catalog → workspace → shopflow_demo → raw → Upload to this volume**.

> Upload only `orders_raw.csv` now. We'll use the day 2 file later.

Run `display(dbutils.fs.ls(RAW_PATH))`.

> There's our file, sitting in the volume.

## Part 4 · Bronze: read the raw file (9:00–14:00)

Run the bronze cell. **Expected: `rows: 1020`**, every column a `string`.

> Notice I did **not** use `inferSchema`. I read everything as text.
> Why? Because real files have junk in them. If Spark guesses a column is a number and then finds "N/A", the load can fail at 3 AM.
> In bronze, we keep everything exactly as it arrived, and we add two columns: which file the row came from, and when we loaded it. That's your audit trail.

Run `saveAsTable("orders_bronze")`.

> And that's our bronze table, saved as a Delta table.

## Part 5 · Find the problems (14:00–18:00)

Run the checks cell. **Expected:**

| rows | distinct_orders | missing_customer | amount_not_a_number | negative_amount | bad_timestamp |
|---|---|---|---|---|---|
| 1020 | 1000 | 8 | 6 | 5 | 4 |

> 1,020 rows but only 1,000 distinct orders, so 20 duplicates.
> 8 orders with no customer. 6 amounts that aren't numbers. 5 negative amounts. 4 broken dates.
> This is what real data looks like.

Run the status cell.

> And look at status: " Completed" with a space, "COMPLETED" in capitals, " Pending"... To a computer these are all different values. Your revenue report would be wrong.

## Part 6 · Silver: clean the data (18:00–25:00)

Walk through the silver cell line by line before running it.

> Four things happen here.
> One: `dropDuplicates` removes the exact copies.
> Two: `try_cast` gives every column its real type. If a value can't be converted, it becomes null instead of crashing the job.
> Three: `trim` and `lower` fix the status text. And some orders have no channel, so we label those `unknown`.
> Four: every row that breaks a rule gets a **reason**, and goes to quarantine. We never silently throw data away.

Run it. **Expected:**

```
bronze rows:      1020
after dedup:      1000
silver (clean):   977
quarantine (bad): 23
```

Run the quarantine reasons cell. **Expected:** missing customer 8, amount not a number 6, negative amount 5, bad timestamp 4.

> 977 clean orders, and 23 bad rows parked with a reason. Tomorrow someone can fix them at the source.

## Part 7 · Save Delta tables and query with SQL (25:00–29:00)

Run the save cell, then the first SQL cell. **Expected:**

| status | orders | revenue |
|---|---|---|
| completed | 784 | 357156.53 |
| cancelled | 93 | 49468.73 |
| returned | 62 | 22815.56 |
| pending | 38 | 19040.56 |

> Four clean status values now. Same table, Python or SQL, your choice.

Run the monthly revenue SQL cell.

> Revenue by channel and month, ready for a dashboard. That `unknown` row is the orders without a channel; we kept them instead of losing their revenue.

## Part 8 · Day 2: MERGE (29:00–33:00)

> Real pipelines run every day. Tomorrow a new file arrives: some orders changed status, from pending to completed or cancelled, and there are brand-new orders.
> If we just append, we get duplicates. If we overwrite, we lose history. The answer is **MERGE**.

Upload `orders_day2.csv` to the same volume. Run the day 2 cell. **Expected: `rows in day 2 file: 99`.**

Run the MERGE cell. **Expected:**

| num_affected_rows | num_updated_rows | num_deleted_rows | num_inserted_rows |
|---|---|---|---|
| 98 | 35 | 0 | 63 |

> 35 orders updated, 63 inserted, in one statement. Update what exists, insert what's new.
> And because of the `t.status <> s.status` condition, if this file runs again, nothing gets updated twice.

## Part 9 · Time travel (33:00–35:30)

Run `DESCRIBE HISTORY`.

> Every change to a Delta table is a new version. Version 0 is when we created it, version 1 is the MERGE. Who, when, what operation, how many rows.

Run the version comparison. **Expected:**

| version | orders | pending |
|---|---|---|
| version 0 | 977 | 38 |
| latest | 1040 | 6 |

> Yesterday: 977 orders, 38 pending. Today: 1,040 orders, only 6 still pending. Same table, two points in time.
> If a bad load ever breaks your table, you can query the old version, or restore it.

## Part 10 · Recap (35:30–36:30)

> In about 35 minutes we built: a bronze table with an audit trail, a clean silver table with quarantine, a daily MERGE, and time travel.
> This is the foundation of every lakehouse.

## Part 11 · The bootcamp, fees and next steps (36:30–40:00)

**On screen:** the bootcamp banner, then the syllabus slide.

> If you enjoyed this, I'm starting my **first live batch: the 4-week Databricks + PySpark Bootcamp**, in English.
>
> 12 live sessions, three a week, with recordings if you miss one.
> Week 1: Databricks and PySpark foundations. Week 2: joins, window functions and Spark SQL. Week 3: Delta Lake and the full medallion lakehouse. Week 4: jobs, performance, and interview preparation.
> By the end you'll have a complete ShopFlow lakehouse project on your GitHub, something real to show in interviews.
>
> **The fee is [₹ price] for India, [$ price] outside India.** The first batch has an early-bird price of [₹ early-bird price] until [date], and seats are limited to [N] so I can answer everyone's questions.
>
> If you want to join, fill in the form, link in the description and pinned comment. I'll contact everyone who fills it, with the batch dates and payment details.
>
> And if you're not ready yet, no problem: subscribe, comment below what you'd like to learn next, and keep practising with this notebook.
>
> Thank you for watching, see you in the bootcamp!

**On screen at the end (10–15 s):** the form link and the GitHub link.

---

## Description for the Premiere (paste into YouTube)

```
Build your first Databricks pipeline: from a messy CSV file to a clean Delta table, step by step. Free demo class for the 4-week Databricks + PySpark Bootcamp.

📝 Want to join the bootcamp? Fill the form: [FORM LINK]
💻 Notebook + data files: https://github.com/Kornelius99/databricks-masterclass/tree/main/live-demo
🆓 Databricks Free Edition: https://www.databricks.com/learn/free-edition

Chapters
00:00 Welcome
02:30 What a data engineer does
05:00 Setup: schema and volume
09:00 Bronze: read the raw file
14:00 Find the problems
18:00 Silver: clean, type, quarantine
25:00 Delta tables + SQL
29:00 Day 2: MERGE
33:00 Time travel
35:30 Recap
36:30 The 4-week Databricks + PySpark Bootcamp

#Databricks #PySpark #DataEngineering #DeltaLake
```

Update the chapter times after you edit the recording.
