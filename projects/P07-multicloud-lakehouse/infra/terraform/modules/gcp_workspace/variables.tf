variable "prefix" {
  type        = string
  description = "Short name used in resource names"
}
variable "region" {
  type        = string
  description = "GCP region, e.g. me-central2"
}
variable "project_id" {
  type        = string
  description = "GCP project that hosts the workspace and buckets"
}
variable "databricks_account_id" {
  type        = string
  description = "Databricks account id"
}
variable "labels" {
  type        = map(string)
  description = "Labels on every resource"
  default     = {}
}
