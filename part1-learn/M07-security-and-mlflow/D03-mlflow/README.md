# D03: MLflow for data engineers

Part of the Databricks Masterclass full course ([course map](../../../docs/full-course.md)).

## Run it
```bash
python lesson.py
```
Every output in the video comes from this file. On Databricks, paste it into a notebook and delete the local Spark block.

## What MLflow gives you
- **Tracking**: every run's parameters, metrics and model, saved
- **Models**: one standard format, loadable anywhere
- **Registry**: versions and aliases like **champion**
- On Databricks: built in, models governed in **Unity Catalog**

## The production version
- Features from **tables**, computed **as of** the prediction date: no leakage
- Models registered in **Unity Catalog**: catalog.schema.model, with grants
- A scheduled **batch scoring job** writes **gold** with model_version and score_date
- Monitor **drift** and accuracy; roll back by moving the **alias**

## Interview questions
- **Why MLflow?** Reproducible runs, one model format, versions and aliases
- **What's an alias for?** Deploy or roll back by moving a pointer, no code change
- **Why score probabilities, not 0/1?** Rare events: ranking beats a 50% threshold
- **What is data leakage?** Features that include information from after the prediction date
- **How do you score 100M rows?** spark_udf on the registered model, written to a Delta table

## Next
- Build **Project 9: churn prediction** from the GitHub repo
- Then: **interview prep**, with real senior questions
