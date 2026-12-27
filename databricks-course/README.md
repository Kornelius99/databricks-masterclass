# Databricks for Data Engineering: follow the labs in Databricks

This folder holds `rf.py`, the small data generator used in every lab of the
*Databricks for Data Engineering* course. RideFlow is a fictional, Uber-style
ride-hailing company. All of its data is synthetic and seeded, so you get the
same rows as the video.

## Set up once (Databricks Free Edition)

1. Sign up for **Databricks Free Edition**. You don't need a credit card. Choose Free Edition, not the cloud trial.
2. Go to **Workspace** → **Create** → **Git folder**, and paste this repository's URL:
   `https://github.com/Kornelius99/databricks-masterclass`
3. Go to **Catalog** → **workspace** → **default** → **Create** → **Volume**, and name it `labs`.
   This is where lab files and Delta tables go.

## For each lab

1. Open the Git folder's `databricks-course` folder → **Create** → **Notebook**.
2. Top right: **Connect** → **Serverless**.
3. In the first cell:

```python
import os, sys
sys.path.append(os.getcwd())          # the notebook's folder, where rf.py is
import rf
from pyspark.sql import functions as F, Window
BASE = "/Volumes/workspace/default/labs"   # use this instead of local folders
```

4. Type the lab's code from the video. Wherever the video uses a local
   folder (for example `"bronze/trips"`), use `f"{BASE}/<lab>/bronze/trips"`.
   Volumes work with both Spark and plain Python `open()`.

Three labs need tools that run on your laptop: **22** (pytest), **38** (a
local mock API) and **65** (pytest). Run those with local Spark, as set up in
chapter 0.2.

Menus in Databricks change between releases. If a button has moved, search
for it with the search bar at the top of the workspace.
