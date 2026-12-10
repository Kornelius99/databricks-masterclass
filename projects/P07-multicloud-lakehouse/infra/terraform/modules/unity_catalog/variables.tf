variable "cloud" {
  type        = string
  description = "azure, aws or gcp"
  validation {
    condition     = contains(["azure", "aws", "gcp"], var.cloud)
    error_message = "cloud must be azure, aws or gcp."
  }
}
variable "region" {
  type        = string
  description = "Cloud region of the workspace and storage"
}
variable "prefix" {
  type        = string
  description = "Short name used in every resource name, e.g. fleet-dev"
}
variable "catalog_name" {
  type        = string
  description = "Unity Catalog catalog, e.g. fleet_dev"
}
variable "storage_root" {
  type        = string
  description = "abfss://, s3:// or gs:// URL for managed tables"
}
variable "landing_root" {
  type        = string
  description = "abfss://, s3:// or gs:// URL where raw files arrive"
}
variable "azure_access_connector_id" {
  type        = string
  description = "Azure only: resource id of the Databricks access connector"
  default     = null
}
variable "aws_role_arn" {
  type        = string
  description = "AWS only: IAM role Unity Catalog assumes to reach S3"
  default     = null
}
variable "engineers_group" {
  type        = string
  description = "Account group of data engineers"
  default     = "data-engineers"
}
variable "analysts_group" {
  type        = string
  description = "Account group of analysts (read only)"
  default     = "analysts"
}
