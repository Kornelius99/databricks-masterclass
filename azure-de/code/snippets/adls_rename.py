# Real Azure: DFS endpoint + managed identity. Not runnable on Azurite.
from azure.identity import DefaultAzureCredential
from azure.storage.filedatalake import DataLakeServiceClient

dl = DataLakeServiceClient("https://stlakerideflowdev.dfs.core.windows.net",
                           credential=DefaultAzureCredential())
fs = dl.get_file_system_client("landing")

d = fs.get_directory_client("sqlserver/trips")
d.rename_directory("landing/sqlserver/trips_v1")        # ONE atomic call

# directory-level permission: the ingest identity can write here, nobody else
d.set_access_control(acl="user::rwx,group::r-x,other::---,"
                         "user:<ingest-sp-object-id>:rwx")
