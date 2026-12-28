# Databricks Data Engineer Associate Exam Prep · Section 4: Lakeflow Jobs: tasks, dependencies, triggers, retries, repair runs, task values
# The code from the video, in the order it is shown.

# ---- Task values
# (shown, not run) Shown, not run: dbutils is available in Databricks notebooks.
# # in task "ingest"
# dbutils.jobs.taskValues.set(key="rows_loaded", value=1532)
# 
# # in task "transform"
# rows = dbutils.jobs.taskValues.get(taskKey="ingest", key="rows_loaded", default=0)
# if rows == 0:
#     dbutils.notebook.exit("nothing to do")

