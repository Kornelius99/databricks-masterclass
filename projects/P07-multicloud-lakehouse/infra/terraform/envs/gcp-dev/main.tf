# GCP, Dammam (me-central2), dev. Auth: a service account via workload identity federation in CI.
terraform {
  required_version = ">= 1.6"
  required_providers {
    google     = { source = "hashicorp/google", version = "~> 6.10" }
    databricks = { source = "databricks/databricks", version = "~> 1.60" }
  }
  backend "gcs" {} # bucket and prefix in backend.hcl
}

provider "google" {
  project = var.project_id
  region  = "me-central2"
}

provider "databricks" {
  alias      = "account"
  host       = "https://accounts.gcp.databricks.com"
  account_id = var.databricks_account_id
}

module "workspace" {
  source                = "../../modules/gcp_workspace"
  providers             = { databricks.account = databricks.account }
  prefix                = "fleet-dev"
  region                = "me-central2"
  project_id            = var.project_id
  databricks_account_id = var.databricks_account_id
  labels                = { owner = "data-platform", env = "dev" }
}

provider "databricks" {
  host = module.workspace.workspace_url
}

module "unity_catalog" {
  source       = "../../modules/unity_catalog"
  cloud        = "gcp"
  region       = "me-central2"
  prefix       = "fleet-dev"
  catalog_name = "fleet_dev"
  storage_root = module.workspace.storage_root
  landing_root = module.workspace.landing_root
}

output "workspace_url" {
  description = "Put this in deploy/databricks.yml (gcp_dev target)"
  value       = module.workspace.workspace_url
}
