output "workspace_url" {
  description = "https URL of the workspace"
  value       = "https://${azurerm_databricks_workspace.this.workspace_url}"
}
output "access_connector_id" {
  description = "Identity Unity Catalog uses to reach storage"
  value       = azurerm_databricks_access_connector.uc.id
}
output "storage_root" {
  description = "abfss URL for managed tables"
  value       = "abfss://lakehouse@${azurerm_storage_account.lake.name}.dfs.core.windows.net/fleet"
}
output "landing_root" {
  description = "abfss URL for raw files"
  value       = "abfss://landing@${azurerm_storage_account.lake.name}.dfs.core.windows.net/telemetry"
}
