import sys, os, pytest
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
from pyspark.sql import SparkSession

@pytest.fixture(scope="session")          # one Spark for the whole run: starting Spark is the slow part
def spark():
    s = (SparkSession.builder.master("local[2]").appName("tests")
         .config("spark.sql.shuffle.partitions", "2").config("spark.ui.enabled", "false").getOrCreate())
    s.sparkContext.setLogLevel("OFF")
    yield s
    s.stop()
