variable "prefix" {
  type        = string
  description = "Short name used in resource names"
}
variable "region" {
  type        = string
  description = "AWS region, e.g. me-central-1"
}
variable "databricks_account_id" {
  type        = string
  description = "Databricks account id (not a secret; used as the IAM external id)"
}
variable "cross_account_role_arn" {
  type        = string
  description = "IAM role Databricks uses to launch compute in your account"
}
variable "root_bucket_name" {
  type        = string
  description = "Workspace root bucket (DBFS root)"
}
variable "tags" {
  type        = map(string)
  description = "Tags on every resource"
  default     = {}
}
