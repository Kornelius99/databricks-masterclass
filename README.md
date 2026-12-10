# Databricks Masterclass

Free, project-based course from zero to Databricks data engineer, taught on the **Lakehouse Lab** YouTube channel.
**10 prerequisites + 30 core lessons + 10 end-to-end projects**, with Azure, AWS and GCP covered equally.

Every query and every line of code in the videos runs for real, and the same code is in this repo.
The tests in `tests/` re-run each lesson on Apache Spark and check that the results still match what the video says.

## Start here
1. Set up a free place to run the code: [docs/setup.md](docs/setup.md) (Databricks Free Edition, or local Spark).
2. Watch a lesson, then open its folder below and run the files in order.
3. Do the homework before watching the next lesson. Answers come with the next lesson.

## Course map
| Part | What | Status |
|---|---|---|
| Prerequisites | P01 to P10: SQL, Python, data modelling, ETL, big data, cloud, Git, file formats | P01 available |
| Core masterclass | Days 1 to 30: Spark, Delta Lake, pipelines, Unity Catalog, streaming, clouds, AI, architecture | D01 to D03 available |
| Projects | 10 end-to-end builds, beginner to architect | Specs ready |

Want it all in one video? Watch the **[full course on YouTube](https://www.youtube.com/watch?v=7xb9Ll8W7KU)** (5 hours) and follow along with the [course map](docs/full-course.md).

Full plan: [docs/curriculum.md](docs/curriculum.md) · Projects: [docs/projects.md](docs/projects.md) · Skills by job level: [docs/skills-matrix.md](docs/skills-matrix.md)

## Lessons
| # | Lesson | Video | Files |
|---|---|---|---|
| P01 | SQL foundations for data engineers | _link added on release_ | [prerequisites/P01-sql-foundations](prerequisites/P01-sql-foundations) |
| D01 | The Databricks platform, explained | in the [full course](docs/full-course.md) | [part1-learn/M04-databricks-platform/D01-platform](part1-learn/M04-databricks-platform/D01-platform) |
| D02 | One lakehouse on Azure, AWS and GCP | in the [full course](docs/full-course.md) | [part1-learn/M04-databricks-platform/D02-three-clouds](part1-learn/M04-databricks-platform/D02-three-clouds) |
| D03 | MLflow for data engineers | in the [full course](docs/full-course.md) | [part1-learn/M07-security-and-mlflow/D03-mlflow](part1-learn/M07-security-and-mlflow/D03-mlflow) |

## Each lesson folder contains
- `README.md`: notes, key ideas, the traps, interview questions and homework
- `01_setup.sql`: creates the tables and loads the sample data
- `02_lesson.sql`: every query from the video, in order
- `notebook.py`: the same lesson as a Databricks notebook (Workspace > Import)

The D lessons in `part1-learn/` mix SQL and Python, so each has one `lesson.py` instead: run it with
`python lesson.py`, or paste it into a Databricks notebook (delete the local Spark block; `spark` already exists there).

## Run the checks locally
```bash
pip install -r requirements-ml.txt   # or requirements.txt to skip the MLflow lesson
pytest -q tests
```
Needs Java 17 or newer, because PySpark runs on the JVM.

## Licence
MIT. Use it, share it, teach with it.
