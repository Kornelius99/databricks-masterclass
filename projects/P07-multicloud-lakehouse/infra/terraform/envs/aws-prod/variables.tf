variable "databricks_account_id" {
  type        = string
  description = "Databricks account id"
}
variable "cross_account_role_arn" {
  type        = string
  description = "IAM role Databricks uses to launch compute"
}
