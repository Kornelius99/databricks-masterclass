# Data Modelling for Data Engineers

Part of the **Data Engineering Full Course (11 hours)** on Lakehouse Lab.
Each file holds the code from one chapter of the video, in the order it appears on screen.

| Chapter | Code |
|---|---|
| What data modelling is, OLTP vs OLAP, and why raw tables are hard to report on | [01_intro.sql](01_intro.sql) |
| Module 1: choose the grain, build the fact table, additive vs semi-additive measures | [02_grain_facts.sql](02_grain_facts.sql) |
| Module 2: dimensions, a date dimension, surrogate keys and the unknown member | [03_dimensions.sql](03_dimensions.sql) |
| Module 3: the star schema, the same question in fewer joins, and proving it matches | [04_star.sql](04_star.sql) |
| Module 4: slowly changing dimensions: Type 1 vs Type 2, and what each does to your reports | [05_scd.sql](05_scd.sql) |
| Module 5: transaction, periodic snapshot, accumulating snapshot and factless facts | [06_fact_types.sql](06_fact_types.sql) |
| Module 6: role-playing, degenerate, junk dimensions and bridge tables | [07_patterns.sql](07_patterns.sql) |
| Module 7: modelling in a lakehouse: medallion layers, One Big Table, Data Vault | [08_lakehouse.sql](08_lakehouse.sql) |
