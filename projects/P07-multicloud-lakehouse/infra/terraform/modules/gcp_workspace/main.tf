terraform {
  required_providers {
    google     = { source = "hashicorp/google", version = "~> 6.10" }
    databricks = { source = "databricks/databricks", version = "~> 1.60", configuration_aliases = [databricks.account] }
  }
}

resource "google_storage_bucket" "this" {
  for_each                    = toset(["landing", "lakehouse"])
  name                        = "${var.prefix}-${each.key}-${var.region}"
  project                     = var.project_id
  location                    = var.region
  uniform_bucket_level_access = true
  public_access_prevention    = "enforced"
  versioning {
    enabled = true
  }
  labels = var.labels
}

resource "databricks_mws_workspaces" "this" {
  provider       = databricks.account
  account_id     = var.databricks_account_id
  workspace_name = var.prefix
  location       = var.region
  cloud_resource_container {
    gcp {
      project_id = var.project_id
    }
  }
}
