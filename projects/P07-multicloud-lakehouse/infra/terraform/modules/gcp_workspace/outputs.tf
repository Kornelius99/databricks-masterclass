output "workspace_url" {
  description = "https URL of the workspace"
  value       = databricks_mws_workspaces.this.workspace_url
}
output "storage_root" {
  description = "gs URL for managed tables"
  value       = "gs://${google_storage_bucket.this["lakehouse"].name}/fleet"
}
output "landing_root" {
  description = "gs URL for raw files"
  value       = "gs://${google_storage_bucket.this["landing"].name}/telemetry"
}
