from azure.identity import DefaultAzureCredential
from azure.storage.filedatalake import DataLakeServiceClient
dl = DataLakeServiceClient("https://stlakerideflowprod.dfs.core.windows.net",
                           credential=DefaultAzureCredential())
d = dl.get_file_system_client("silver").get_directory_client("trips")

ENG = "<object-id-of-grp-data-engineers>"
# 1) existing children: ACCESS acl, applied recursively (can take a while on big trees)
d.update_access_control_recursive(acl=f"group:{ENG}:r-x")
# 2) future children: DEFAULT acl, so new files inherit it
d.update_access_control_recursive(acl=f"default:group:{ENG}:r-x")
# 3) parents need x too:  /  (container root)  ->  trips
dl.get_file_system_client("silver").get_directory_client("/").set_access_control(
    acl=f"user::rwx,group::r-x,other::---,group:{ENG}:--x")
