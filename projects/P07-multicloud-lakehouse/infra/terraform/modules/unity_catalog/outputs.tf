output "catalog" {
  description = "Catalog name"
  value       = databricks_catalog.this.name
}
output "jobs_service_principal" {
  description = "Application id the jobs run as"
  value       = databricks_service_principal.jobs.application_id
}
