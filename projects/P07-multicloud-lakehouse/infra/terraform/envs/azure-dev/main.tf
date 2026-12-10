# Azure, UAE North, dev. Auth: `az login` locally, OIDC (workload identity federation) in CI. No secrets in this folder.
terraform {
  required_version = ">= 1.6"
  required_providers {
    azurerm    = { source = "hashicorp/azurerm", version = "~> 4.10" }
    databricks = { source = "databricks/databricks", version = "~> 1.60" }
  }
  backend "azurerm" {} # values in backend.hcl, passed with -backend-config
}

provider "azurerm" {
  features {}
  subscription_id = var.subscription_id
}

module "workspace" {
  source               = "../../modules/azure_workspace"
  prefix               = "fleet-dev"
  region               = "uaenorth"
  storage_account_name = "stfleetdevuaen"
  tags                 = { owner = "data-platform", env = "dev", data_class = "internal" }
}

provider "databricks" {
  host = module.workspace.workspace_url
}

module "unity_catalog" {
  source                    = "../../modules/unity_catalog"
  cloud                     = "azure"
  region                    = "uaenorth"
  prefix                    = "fleet-dev"
  catalog_name              = "fleet_dev"
  storage_root              = module.workspace.storage_root
  landing_root              = module.workspace.landing_root
  azure_access_connector_id = module.workspace.access_connector_id
}

output "workspace_url" {
  description = "Put this in deploy/databricks.yml (azure_dev target)"
  value       = module.workspace.workspace_url
}
