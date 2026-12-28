# Set up your laptop for the Data Engineering Full Course

Most of the course runs **free on your own laptop**. Only Databricks, Snowflake and Fabric need a (free) online account.

## 1. Tools you need

| Tool | Used in | Check it works |
|---|---|---|
| Python 3.10 or newer | Python, pandas, PySpark, dbt, DevOps, system design | `python --version` |
| Java 17 or newer | PySpark (Spark runs on Java) | `java -version` |
| Git | Get this repo, DevOps section | `git --version` |
| VS Code (optional) | Open the files and run them block by block | – |
| Docker (optional) | One DevOps chapter | `docker --version` |

### Windows
1. Install **Python** from python.org. On the first screen tick **"Add python.exe to PATH"**.
2. Install **Java 17** (Eclipse Temurin / Adoptium JDK 17, Windows x64 `.msi`). Tick **"Set JAVA_HOME"** during install.
3. Install **Git for Windows** (keep the default options).
4. PySpark on Windows also needs `winutils`. The easiest route is **WSL** (Windows Subsystem for Linux): open PowerShell as administrator, run `wsl --install`, restart, then follow the Linux steps inside Ubuntu.

### macOS
```bash
/bin/bash -c "$(curl -fsSL https://raw.githubusercontent.com/Homebrew/install/HEAD/install.sh)"   # Homebrew, if you don't have it
brew install python@3.12 openjdk@17 git
```
Then follow the instructions Homebrew prints to link Java (`sudo ln -sfn ...`).

### Linux (Ubuntu / Debian, also WSL)
```bash
sudo apt update
sudo apt install -y python3 python3-venv python3-pip openjdk-17-jdk git
```

## 2. Get the code and install the Python packages
```bash
git clone https://github.com/Kornelius99/databricks-masterclass.git
cd databricks-masterclass
python -m venv .venv
source .venv/bin/activate          # Windows PowerShell: .venv\Scripts\Activate.ps1
pip install duckdb pandas pyarrow pyspark delta-spark dbt-duckdb pytest requests
```

Test it:
```bash
python de-full-course/run_sql.py de-full-course/03-sql-for-de/02_select_filter.sql
python full-course-labs/fl05_pyspark_df.py
```
If both print tables, you're ready for every local section.

## 3. Free online accounts (only for these sections)

| Section | Account | Cost |
|---|---|---|
| Databricks + exam prep | **Databricks Free Edition**: sign up on the Databricks website with your email. No cloud account or card needed. | Free |
| Snowflake | **Snowflake free trial** (30 days, comes with trial credits). Pick any cloud and region. | Free trial |
| Microsoft Fabric | **Fabric trial** from the Microsoft Fabric portal (needs a work or school Microsoft account). The notebook code also runs on local PySpark. | Free trial |

Tip: put calendar reminders for when each trial ends, so you never get billed by surprise.

## 4. Common problems
- **`java` not found / `JAVA_HOME is not set`**: reinstall Java 17 and open a new terminal. On macOS run `brew info openjdk@17` for the link command.
- **`python` opens the Microsoft Store (Windows)**: use `py` instead of `python`, or reinstall Python with "Add to PATH" ticked.
- **PySpark hangs on Windows**: use WSL (step 1).
- **Different row order from the video**: without `ORDER BY`, any engine can return rows in any order. The numbers are the same.
