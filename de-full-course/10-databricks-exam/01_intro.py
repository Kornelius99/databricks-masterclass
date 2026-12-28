# Databricks Data Engineer Associate Exam Prep · The exam: format, the 7 sections, and how this prep works
# The code from the video, in the order it is shown.

# ---- Our local lab
print("Spark", spark.version)
spark.sql("CREATE TABLE demo (id INT) USING DELTA")
spark.sql("INSERT INTO demo VALUES (1), (2)")
spark.sql("DESCRIBE DETAIL demo").select("format", "numFiles").show()

