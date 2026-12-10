# Setup: two free ways to run every lesson

## Option 1: Databricks Free Edition (recommended)
1. Sign up for **Databricks Free Edition** on the Databricks website. It's free and needs no cloud account or credit card.
2. In the workspace, open **Workspace > Import** and import the lesson's `notebook.py`.
3. Attach it to **Serverless** compute and choose **Run all**.

Or open the **SQL Editor**, paste `01_setup.sql`, run it, then run the queries in `02_lesson.sql` one at a time.

## Option 2: local Apache Spark (the engine under Databricks)
```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
python tests/run_sql.py prerequisites/P01-sql-foundations
```
Needs Java 17 or newer (`java -version`). This prints every query's result, just like the video.

## Differences you may notice
- Databricks creates **Delta** tables by default. Local Spark uses Parquet unless you add delta-spark; the SQL in the prerequisites works the same on both.
- Row order without `ORDER BY` is not guaranteed on any engine, so your `SELECT *` may list rows in a different order from the video.
- Features that only exist in Databricks (Unity Catalog, Lakeflow, Auto Loader, serverless, Genie) need Free Edition. Lessons say clearly when.
