"""Where tables live. One small class so the same pipeline runs locally (Delta folders)
and on Databricks (Unity Catalog tables) without changing any transformation code."""
from __future__ import annotations

import os
from dataclasses import dataclass

from delta.tables import DeltaTable
from pyspark.sql import DataFrame, SparkSession


def get_spark(app: str = "ecommerce-streaming") -> SparkSession:
    """Local Spark with Delta Lake. On Databricks the existing session is returned."""
    active = SparkSession.getActiveSession()
    if active is not None:
        return active
    from delta import configure_spark_with_delta_pip

    builder = (SparkSession.builder.master("local[2]").appName(app)
               .config("spark.sql.shuffle.partitions", "4")
               .config("spark.ui.enabled", "false")
               .config("spark.ui.showConsoleProgress", "false")
               .config("spark.databricks.delta.snapshotPartitions", "2")
               .config("spark.sql.sources.parallelPartitionDiscovery.parallelism", "4")   # VACUUM lists files with this many tasks
               .config("spark.sql.session.timeZone", "UTC")
               .config("spark.sql.extensions", "io.delta.sql.DeltaSparkSessionExtension")
               .config("spark.sql.catalog.spark_catalog", "org.apache.spark.sql.delta.catalog.DeltaCatalog"))
    spark = configure_spark_with_delta_pip(builder).getOrCreate()
    spark.sparkContext.setLogLevel("ERROR")
    return spark


@dataclass
class Lake:
    """root: a folder (local run) OR catalog: 'catalog.schema' (Databricks run)."""
    spark: SparkSession
    root: str | None = None
    catalog: str | None = None

    def _path(self, name: str) -> str:
        return os.path.join(self.root, name)

    def _table(self, name: str) -> str:
        return f"{self.catalog}.{name}"

    def exists(self, name: str) -> bool:
        if self.catalog:
            return self.spark.catalog.tableExists(self._table(name))
        return DeltaTable.isDeltaTable(self.spark, self._path(name))

    def read(self, name: str) -> DataFrame:
        if self.catalog:
            return self.spark.table(self._table(name))
        return self.spark.read.format("delta").load(self._path(name))

    def write(self, df: DataFrame, name: str, mode: str = "overwrite",
              replace_where: str | None = None, partition_by: str | None = None) -> None:
        """Overwrite a whole table, or only the slice matching replace_where (idempotent reruns)."""
        w = df.write.format("delta").mode(mode)
        if replace_where and self.exists(name):
            w = w.option("replaceWhere", replace_where)
        if partition_by:
            w = w.partitionBy(partition_by)
        if self.catalog:
            w.saveAsTable(self._table(name))
        else:
            w.save(self._path(name))

    def delta(self, name: str) -> DeltaTable:
        if self.catalog:
            return DeltaTable.forName(self.spark, self._table(name))
        return DeltaTable.forPath(self.spark, self._path(name))

    # ---- streaming helpers ----
    def read_stream(self, name: str, **options) -> DataFrame:
        r = self.spark.readStream.format("delta")
        for k, v in options.items():
            r = r.option(k, v)
        return r.table(self._table(name)) if self.catalog else r.load(self._path(name))
