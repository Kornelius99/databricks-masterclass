from azure.identity import DefaultAzureCredential
from azure.storage.filedatalake import DataLakeServiceClient

cred = DefaultAzureCredential()
# tries, in order:  environment variables -> workload identity -> managed identity
#                   -> Azure CLI login (`az login`) -> Azure PowerShell -> ...
# laptop: your az login.   ADF / Function / VM / AKS: its managed identity.
dl = DataLakeServiceClient("https://stlakerideflowprod.dfs.core.windows.net", credential=cred)

# NEVER this in real code:
# conn = "DefaultEndpointsProtocol=https;AccountName=...;AccountKey=<the key>"
