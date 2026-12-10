output "workspace_url" {
  description = "https URL of the workspace"
  value       = databricks_mws_workspaces.this.workspace_url
}
output "uc_role_arn" {
  description = "Role Unity Catalog assumes"
  value       = aws_iam_role.uc.arn
}
output "storage_root" {
  description = "s3 URL for managed tables"
  value       = "s3://${aws_s3_bucket.this["lakehouse"].bucket}/fleet"
}
output "landing_root" {
  description = "s3 URL for raw files"
  value       = "s3://${aws_s3_bucket.this["landing"].bucket}/telemetry"
}
