# Data Engineering Full Course 2027 (11 hours): code for every section

The code for the **[Data Engineering Full Course](https://youtu.be/UwqtiYabRr0)** on the Lakehouse Lab YouTube channel.
Every query and every line of code in the video ran for real; the same code is here, in the order it appears on screen.

**New here?** Set up your laptop first: [SETUP.md](SETUP.md) (Windows, macOS and Linux, plus the free cloud accounts).

## Sections

| Start | Section | Code | Runs on |
|---|---|---|---|
| [0:00:00](https://youtu.be/UwqtiYabRr0?t=0) | Introduction | – | – |
| [0:01:07](https://youtu.be/UwqtiYabRr0?t=67) | Data engineer roadmap 2027 | – (theory) | – |
| [0:12:04](https://youtu.be/UwqtiYabRr0?t=724) | 40 data engineering terms | – (theory) | – |
| [0:35:24](https://youtu.be/UwqtiYabRr0?t=2124) | SQL for data engineering | [03-sql-for-de](03-sql-for-de) | DuckDB (local) |
| [1:00:00](https://youtu.be/UwqtiYabRr0?t=3600) | Data modelling | [04-data-modelling](04-data-modelling) | DuckDB (local) |
| [1:20:20](https://youtu.be/UwqtiYabRr0?t=4820) | Python for data engineering | [05-python-for-de](05-python-for-de) | Python (local) |
| [1:45:07](https://youtu.be/UwqtiYabRr0?t=6307) | Python for data (pandas) | [06-python-for-data](06-python-for-data) | Python + pandas |
| [3:05:45](https://youtu.be/UwqtiYabRr0?t=11145) | PySpark for data engineers | [07-pyspark](07-pyspark) | PySpark (local) or Databricks |
| [4:21:43](https://youtu.be/UwqtiYabRr0?t=15703) | Databricks (two chapters) | [../databricks-course](../databricks-course) | Databricks Free Edition |
| [4:48:15](https://youtu.be/UwqtiYabRr0?t=17295) | Databricks Associate exam prep | [10-databricks-exam](10-databricks-exam) | Databricks Free Edition |
| [5:12:42](https://youtu.be/UwqtiYabRr0?t=18762) | dbt | [11-dbt](11-dbt) | dbt Core + DuckDB (local) |
| [6:23:10](https://youtu.be/UwqtiYabRr0?t=22990) | Snowflake | [12-snowflake](12-snowflake) | Snowflake free trial |
| [7:53:30](https://youtu.be/UwqtiYabRr0?t=28410) | Microsoft Fabric | [13-fabric](13-fabric) | Fabric trial (or local Spark for the notebooks) |
| [9:22:13](https://youtu.be/UwqtiYabRr0?t=33733) | Databricks vs Snowflake vs Fabric | [14-compare-platforms](14-compare-platforms) | – |
| [9:38:20](https://youtu.be/UwqtiYabRr0?t=34700) | DevOps for data engineering | [15-devops](15-devops) | Git, Python, Docker |
| [10:32:40](https://youtu.be/UwqtiYabRr0?t=37960) | System design | [16-system-design](16-system-design) | Python + DuckDB |

## Practise after each section
- **18 hands-on labs** on the ShopFlow data: [../full-course-labs](../full-course-labs)
- **ShopFlow dataset** (customers, orders, order items, products, web events): [../datasets/shopflow](../datasets/shopflow)
- **10 end-to-end projects**, beginner to architect: [../projects](../projects)

## Run the SQL sections in one command
```bash
pip install duckdb
python run_sql.py 03-sql-for-de/02_select_filter.sql
python run_sql.py 04-data-modelling/05_scd.sql --star     # chapters 04 to 08 of data modelling
```
`run_sql.py` builds the same practice database as the video (seeded, so your numbers match) and prints each result.

## Good to know
- Blocks marked **(shown, not run)** were explained on screen but not executed in the video; the comment says why.
- Snowflake and Fabric code needs those platforms' free trials. Everything else runs on your laptop for free.
- Questions or a bug? Open an issue on this repo or leave a comment on the video.
