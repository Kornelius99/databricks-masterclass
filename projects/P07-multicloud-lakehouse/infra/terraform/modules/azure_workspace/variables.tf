variable "prefix" {
  type        = string
  description = "Short name used in resource names"
}
variable "region" {
  type        = string
  description = "Azure region, e.g. uaenorth"
}
variable "storage_account_name" {
  type        = string
  description = "Globally unique, 3-24 lower-case letters and digits"
}
variable "tags" {
  type        = map(string)
  description = "Tags on every resource (owner, cost centre, data classification)"
  default     = {}
}
